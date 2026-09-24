"""Build P2 (two contrasts) + P3 (1,150-step long run) experiment specs, run the automatic checks,
and save the L2 prediction for every arm BEFORE anything executes (predict-before-observe).

  .venv/bin/python src/propose.py --model l2v0      # -> systems/<sys>/experiments/E1xx.json (+ _pred.npz)
                                                    #    approvals/2026-09-24_P2P3.md
Automatic checks (plan §4 'approved' gate):
  keys_bounds    every action names exactly the system's controls, finite, inside bounds
  lengths        each contrast = 150 steps (2 x 75, or one 150-step sweep); long run = 1,150
  budget         server remaining (free budget() call) >= planned steps; cumulative after <= 1,800 (SLOW cap)
  no_open_long   no long run currently open on the system
  prediction     L2 forecast saved and finite for every arm
Specs are left at status 'proposed' -- nothing runs until you approve.
"""
import argparse
import importlib.util
import json
import math
import zlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import BUDGET_TOTAL, Gateway, now  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from pilot_report import load_pilot  # noqa: E402
from schedules import ARM_LEN, FIXED_STATE, LONG_RUN_LEN, contrasts, long_run  # noqa: E402

_spec = importlib.util.spec_from_file_location("l2rt", ROOT / "runtime" / "l2_predict.py")
L2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L2)
SLOW_CAP = 1800


def doc_ranges(system):
    import re
    docs = json.loads((ROOT / "static" / system / "documents.json").read_text())["documents"]
    text = next(d["text"] for d in docs if d["id"].endswith("-initialization"))
    return json.loads(re.search(r"from these ranges: (\{.*?\})\.", text).group(1))


def y0_policy(system, kind, pilot_initial):
    """Contrast arm A: typical y0 (range midpoint); arm B: match arm A's actual initial.
    Long run: opposite side of the documented range from the pilot's y0 (twin head). Fixed-state: no re-roll."""
    ranges = doc_ranges(system)
    if kind == "long_run":
        target = {o: (lo + hi - float(pilot_initial[o]), (hi - lo) / 6.0) for o, (lo, hi) in ranges.items()}
        return {"mode": "opposite_of_pilot", "target": target}
    if system in FIXED_STATE:
        return {"mode": "none (fixed hidden state; same-action arms are replicate-comparable)"}
    return {"mode": "A: typical (range midpoint); B: match A's actual initial",
            "target": {o: ((lo + hi) / 2.0, (hi - lo) / 6.0) for o, (lo, hi) in ranges.items()}}


def check_actions(meta, actions):
    for a in actions:
        if set(a) != set(meta["bounds"]):
            return f"keys {sorted(a)}"
        for c, v in a.items():
            lo, hi = meta["bounds"][c]
            if not (math.isfinite(v) and lo <= v <= hi):
                return f"{c}={v} outside [{lo}, {hi}]"
    return None


def tau90_of(summary, system):
    mv = [v for v in summary[system]["observables"].values() if v["moving"]]
    t = max(max(v["tau90_up"], v["tau90_down"]) for v in mv) if mv else 60
    return float(min(120, max(10, t)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="l2v0")
    args = ap.parse_args()
    meta = load()
    pilot_summary = json.loads((ROOT / "static" / "pilot_summary.json").read_text())
    rows = []
    with Gateway() as g:
        for s in SYSTEMS:
            m = meta[s]
            model = json.loads((ROOT / "models" / s / args.model / "model.json").read_text())
            metrics = json.loads((ROOT / "models" / s / args.model / "metrics.json").read_text())
            head, _ = load_pilot(s)
            remaining = g.budget(s)
            open_long = g.open_long_run(s)
            C = contrasts(s, m)
            la, sections = long_run(s, m, head["actions"], tau90_of(pilot_summary, s), seed=zlib.crc32(s.encode()))
            planned = sum(len(v) for c in C.values() for v in c["arms"].values()) + len(la)
            exps = []
            for i, (cid, c) in enumerate(C.items(), start=1):
                exps.append((f"E10{i}", "contrast", cid, c["name"], c["tests"], c["arms"], None))
            exps.append(("E103", "long_run", "LR", "SLOW long run (one sitting, no resets)",
                         "; ".join(f"{n}: {p}" for n, _, p in sections), {"L": la}, sections))
            exp_dir = ROOT / "systems" / s / "experiments"
            exp_dir.mkdir(parents=True, exist_ok=True)
            spec_rows = []
            for exp_id, kind, cid, name, tests, arms, secs in exps:
                checks = {}
                bad = [check_actions(m, v) for v in arms.values()]
                checks["keys_bounds"] = next((b for b in bad if b), "ok")
                n = sum(len(v) for v in arms.values())
                checks["lengths"] = "ok" if n == (LONG_RUN_LEN if kind == "long_run" else 2 * ARM_LEN) else f"{n} steps"
                checks["budget"] = ("ok" if remaining >= planned and BUDGET_TOTAL - remaining + planned <= SLOW_CAP
                                    else f"remaining {remaining}, planned {planned}")
                checks["no_open_long"] = "ok" if not open_long else f"open long run {open_long['run_id']}"
                preds, diffs = {}, {}
                for arm, acts in arms.items():
                    p = L2.forecast(model, acts)
                    preds[arm] = p
                    np.savez_compressed(exp_dir / f"{exp_id}_pred_{arm}.npz", **{o: v for o, v in p.items()})
                finite = all(np.all(np.isfinite(v)) for p in preds.values() for v in p.values())
                checks["prediction"] = "ok" if finite else "non-finite"
                if {"A", "B"} <= set(preds):
                    diffs = {o: round(float(np.mean(np.abs(preds["A"][o] - preds["B"][o])) / metrics[o]["sigma_proxy"]), 3)
                             for o in preds["A"]}
                spec = {
                    "exp_id": exp_id, "system": s, "kind": kind, "contrast": cid, "name": name,
                    "question": name, "hypotheses_and_signatures": tests,
                    "category_tags": (["long_run", "sustained", "recovery", "composition", "order"] if kind == "long_run"
                                      else ["contrast", "order" if "vs" in name else "composition"]),
                    "sections": [{"name": a, "length": l, "purpose": p} for a, l, p in secs] if secs else None,
                    "arms": {k: {"length": len(v), "actions": v} for k, v in arms.items()},
                    "y0": y0_policy(s, kind, head["initial"]),
                    "long_run": kind == "long_run",
                    "prediction": {"model": args.model, "files": [f"{exp_id}_pred_{a}.npz" for a in arms],
                                   "l2_arm_difference_sigma": diffs,
                                   "note": "L2 v0 is y0-blind and corridor-only: this is the NULL (memoryless, commutative-in-level) forecast"},
                    "checks": checks, "checks_passed": all(v == "ok" for v in checks.values()),
                    "status": "proposed", "created": now(),
                }
                (exp_dir / f"{exp_id}.json").write_text(json.dumps(spec, indent=1))
                spec_rows.append(spec)
            rows.append((s, remaining, planned, sections, spec_rows))
    write_table(rows)


def write_table(rows):
    lines = ["# P2 + P3 approval table (generated; nothing executed)", "",
             "| System | Contrast 1 (150) | Contrast 2 (150) | Long run 1,150: section lengths | Credits now → after | Reserve after | Checks |",
             "|---|---|---|---|---|---|---|"]
    for s, remaining, planned, sections, specs in rows:
        c1, c2, lr = specs
        secs = " + ".join(f"{n.replace('_', ' ')} {l}" for n, l, _ in sections)
        ok = "PASS" if all(x["checks_passed"] for x in specs) else "FAIL: " + "; ".join(
            f"{x['exp_id']} {k}={v}" for x in specs for k, v in x["checks"].items() if v != "ok")
        lines.append(f"| {s} | {c1['name']} | {c2['name']} | {secs} | {remaining} → {remaining - planned} | "
                     f"{remaining - planned} | {ok} |")
    lines += ["", "## What each piece tests (hypotheses / signatures)", ""]
    for s, _, _, sections, specs in rows:
        c1, c2, lr = specs
        lines.append(f"**{s}**")
        lines.append(f"- C1 *{c1['name']}*: {c1['hypotheses_and_signatures']}  (L2 null predicts arm difference "
                     f"{c1['prediction']['l2_arm_difference_sigma'] or 'n/a'} σ)")
        lines.append(f"- C2 *{c2['name']}*: {c2['hypotheses_and_signatures']}  (L2 null predicts arm difference "
                     f"{c2['prediction']['l2_arm_difference_sigma'] or 'n/a'} σ)")
        lines.append("- Long run: " + " | ".join(f"{n} ({l})" for n, l, _ in sections))
        lines.append("")
    out = ROOT / "approvals" / "2026-09-24_P2P3.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:4 + len(rows)]))
    print(f"\nwrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
