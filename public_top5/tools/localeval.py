"""Local evaluation of model folders on every real run of a system (read-only; direction only, much of it is in-sample).

  .venv/bin/python public_top5/tools/localeval.py --system market --folder models/release/top5/R1/market \
      [--folder2 models/release/top5/R2/market] [--late 1150]

Runs: data/runs/<system>/*.jsonl (pilots, contrasts, the E103L long run) with the E103L continuation segments
data/reserve/<system>/<run>.W*-<system>.jsonl appended, plus the Wave-2 fresh resets data/reserve/<system>/<run>.jsonl.
Score per step and observable: 1 / (1 + |pred - truth| / sigma), sigma = SD of every local reading of that observable
(src/recipes.py convention; public sigma can differ). For each observable prints the score, the median signed error
(pred - truth), and the score-optimal constant shift b* and scale a* with their local gains, overall and for t > --late.

Library use: load_runs(system), sigmas(runs), predict(folder, run) -> {obs: array}, knob_table(...).
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
_MODS = {}


def _read(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


def _collect(lines, acts, obs):
    for r in lines:
        if r.get("kind") == "sent":
            acts[r["t"]] = r["action"]
        elif r.get("kind") == "ok":
            obs[r["t"]] = r["observation"]


def load_runs(system):
    """[{exp, run_id, initial, actions (list, t = 1..T), y {obs: array len T, nan where missing}, t (1..T), T}]"""
    out = []
    res = ROOT / "data" / "reserve" / system
    files = sorted((ROOT / "data" / "runs" / system).glob("*.jsonl"))
    files += sorted(p for p in res.glob("*.jsonl") if ".W" not in p.name) if res.exists() else []
    for f in files:
        lines = _read(f)
        h = lines[0]
        if h.get("kind") != "header" or "initial" not in h:
            continue
        acts, obs = {}, {}
        _collect(lines[1:], acts, obs)
        if res.exists():
            for seg in sorted(res.glob(f"{h['run_id']}.W*-{system}.jsonl")):
                _collect(_read(seg)[1:], acts, obs)
        T = max(obs) if obs else 0
        if T < 5 or any(t not in acts for t in range(1, T + 1)):
            continue
        names = list(h["initial"])
        y = {o: np.array([float(obs[t][o]) if t in obs else np.nan for t in range(1, T + 1)]) for o in names}
        out.append({"exp": h.get("exp_id", "?"), "run_id": h["run_id"], "initial": dict(h["initial"]),
                    "actions": [acts[t] for t in range(1, T + 1)], "y": y, "t": np.arange(1, T + 1), "T": T})
    return out


def sigmas(runs):
    obs = list(runs[0]["y"])
    return {o: float(np.nanstd(np.concatenate([r["y"][o] for r in runs]))) or 1.0 for o in obs}


def load(folder):
    folder = str(folder)
    if folder not in _MODS:
        p = ROOT / folder / "predict.py"
        spec = importlib.util.spec_from_file_location("le_%d" % len(_MODS), str(p))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODS[folder] = mod
    return _MODS[folder]


def predict(folder, run):
    rows = load(folder).predict(dict(run["initial"]), list(run["actions"]), {})
    return {o: np.array([float(r[o]) for r in rows]) for o in run["y"]}


def step_scores(pred, run, sig):
    return {o: 1.0 / (1.0 + np.abs(pred[o] - run["y"][o]) / sig[o]) for o in run["y"]}


def _best(fn, grid):
    vals = [fn(g) for g in grid]
    i = int(np.nanargmax(vals))
    return grid[i], vals[i]


def knob_table(folder, runs, sig, late=1150, mask_fn=None):
    """Per observable: score, median err, best shift / scale (all rows and t > late). mask_fn(run) -> bool array."""
    E, Y, L, M = {}, {}, [], []
    for r in runs:
        p = predict(folder, r)
        ok = ~np.isnan(r["y"][next(iter(r["y"]))])
        m = mask_fn(r) if mask_fn else np.ones(r["T"], bool)
        for o in r["y"]:
            E.setdefault(o, []).append((p[o] - r["y"][o])[ok & m])
            Y.setdefault(o, []).append(p[o][ok & m])
        L.append((r["t"] > late)[ok & m])
    L = np.concatenate(L)
    tab = {}
    for o in E:
        e, y = np.concatenate(E[o]), np.concatenate(Y[o])
        s = sig[o]
        row = {"n": int(len(e)), "n_late": int(L.sum())}
        for tag, sel in (("all", np.ones(len(e), bool)), ("late", L)):
            if sel.sum() == 0:
                continue
            ee, yy = e[sel], y[sel]
            base = float(np.mean(1 / (1 + np.abs(ee) / s)))
            span = max(3 * float(np.median(np.abs(ee))), 1e-9)
            b, vb = _best(lambda b: float(np.mean(1 / (1 + np.abs(ee - b) / s))), list(np.linspace(-span, span, 121)))
            a, va = _best(lambda a: float(np.mean(1 / (1 + np.abs(ee + (a - 1) * yy) / s))), list(np.linspace(0.5, 1.5, 101)))
            row[tag] = {"score": round(base, 4), "med_err": round(float(np.median(ee)), 4),
                        "best_shift": round(-b, 4), "gain_shift": round(vb - base, 4),
                        "best_scale": round(a, 3), "gain_scale": round(va - base, 4)}
        tab[o] = row
    return tab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--folder", required=True)
    ap.add_argument("--folder2")
    ap.add_argument("--late", type=int, default=1150)
    a = ap.parse_args()
    runs = load_runs(a.system)
    sig = sigmas(runs)
    out = {"system": a.system, "runs": [(r["exp"], r["T"]) for r in runs], "sigma": {k: round(v, 4) for k, v in sig.items()}}
    for tag, f in (("folder", a.folder), ("folder2", a.folder2)):
        if not f:
            continue
        tot = {o: [] for o in sig}
        per_run = {}
        for r in runs:
            sc = step_scores(predict(f, r), r, sig)
            for o in sc:
                tot[o].append(sc[o][~np.isnan(sc[o])])
            per_run[f"{r['exp']}:{r['run_id'][:6]}"] = round(float(np.nanmean([np.nanmean(v) for v in sc.values()])), 4)
        out[tag] = {"path": f, "per_obs": {o: round(float(np.mean(np.concatenate(v))), 4) for o, v in tot.items()},
                    "per_run": per_run, "knobs": knob_table(f, runs, sig, a.late)}
    sys.stdout.write(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
