"""Recalibrated promotion gate (plan §7 promotion rule; recalibrated 2026-09-24 after the L2 v1 public result).

  .venv/bin/python src/gate.py --retro      # re-judge the L2 v1 promotion with this gate, against the public truth

A candidate replaces a system's BEST-KNOWN model (models/best_known.json) only if ALL of:
  G1 out-of-run (primary)  HOL: hold out the whole long run L. Candidate and best-known recipes see the same short
                           runs (a pilot-only best-known stays fixed) and forecast L from reset.
                           gain over L >= margin (0.01; 0.02 when the candidate config was picked on HOL from several)
                           AND 50-step block-bootstrap P(gain > 0) >= 0.8
                           AND gain beyond the longest training run (t >= Hmax) >= 0
  G2 in-run (necessary)    FC k = 400/700/1000 with both recipes refitted on identical folds: mean gain >= 0.
                           FC is never sufficient: the candidate sees the first k steps of the run it is scored on.
  G3 public (before final) paired public gain >= T (plan §10.1); a public loss > T reverts to the best-known folder.
Short-horizon folds (LORO / LOEO) are reported only; they never decide promotion.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2v1 as V  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from recipes import FixedRecipe, L2Recipe, PersistenceRecipe, exported_spec, step_scores, system_data  # noqa: E402

BLOCK = 50
MARGIN, MARGIN_SELECTED, P_MIN = 0.01, 0.02, 0.8


def hol_scores(sd, recipe):
    pred = recipe.fit(sd, [(r, None) for r in sd["short"]])(sd["long"])
    return step_scores(sd, pred, sd["long"])


def fc_scores(sd, recipe):
    L = sd["long"]
    t = np.arange(len(L["actions"]))
    out = []
    for k in V.FC_CUTS:
        pred = recipe.fit(sd, [(r, None) for r in sd["short"]] + [(L, t < k)])(L)
        out.append(float(step_scores(sd, pred, L)[k:].mean()))
    return np.array(out)


def block_bootstrap(d, seed=0, n=4000):
    nb = int(np.ceil(len(d) / BLOCK))
    blocks = np.array([d[i * BLOCK:(i + 1) * BLOCK].mean() for i in range(nb)])
    w = np.array([len(d[i * BLOCK:(i + 1) * BLOCK]) for i in range(nb)], float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nb, size=(n, nb))
    means = (blocks[idx] * w[idx]).sum(axis=1) / w[idx].sum(axis=1)
    return float((means > 0).mean())


def judge(sd, cand, inc, selected=False, cache=None):
    """Returns the gate record for candidate vs incumbent on one system. cache: dict reused for incumbent scores."""
    cache = {} if cache is None else cache
    key = getattr(inc, "name", "inc")
    if key not in cache:
        cache[key] = (hol_scores(sd, inc), fc_scores(sd, inc))
    hi, fi = cache[key]
    hc, fcc = hol_scores(sd, cand), fc_scores(sd, cand)
    d = hc - hi
    ex = np.arange(len(d)) >= sd["Hmax"]
    margin = MARGIN_SELECTED if selected else MARGIN
    rec = {"hol_cand": round(float(hc.mean()), 4), "hol_inc": round(float(hi.mean()), 4),
           "gain_hol": round(float(d.mean()), 4), "gain_extrap": round(float(d[ex].mean()), 4),
           "p_hol": round(block_bootstrap(d), 3), "gain_fc": round(float((fcc - fi).mean()), 4), "margin": margin}
    fails = []
    if rec["gain_hol"] < margin:
        fails.append(f"G1 gain {rec['gain_hol']:+.3f} < {margin}")
    if rec["p_hol"] < P_MIN:
        fails.append(f"G1 P {rec['p_hol']:.2f} < {P_MIN}")
    if rec["gain_extrap"] < 0:
        fails.append(f"G1 extrap {rec['gain_extrap']:+.3f} < 0")
    if rec["gain_fc"] < 0:
        fails.append(f"G2 FC {rec['gain_fc']:+.3f} < 0")
    rec["promote"], rec["fails"] = not fails, fails
    return rec


def retro():
    """Would this gate have promoted L2 v1 over the incumbent of the time? Compare with the public outcome."""
    meta = load()
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    reg = json.loads((ROOT / "models" / "best_known.json").read_text())
    out = {}
    print(f"{'system':17s} {'public v1-inc':>13s} | {'HOL':>7s} {'P':>5s} {'extrap':>7s} {'FC':>7s} | gate    | old rule | outcome")
    for s in SYSTEMS:
        sd = system_data(s, meta[s], census)
        hist = {h["version"]: h["score"] for h in reg[s]["history"]}
        inc_name = "l2v0" if s != "social_contagion" else "T3 persistence"
        inc = (FixedRecipe(json.loads((ROOT / "models" / s / "l2v0" / "model.json").read_text()), "v0")
               if inc_name == "l2v0" else PersistenceRecipe())
        r = judge(sd, L2Recipe(exported_spec(s), "v1"), inc)
        pub = hist.get("l2v1", np.nan) - hist.get(inc_name, np.nan)
        old = s != "traffic"                     # the old rule promoted and we uploaded all but traffic
        if np.isnan(pub):
            outcome = "not uploaded"
        else:
            outcome = "correct" if (r["promote"] == (pub > 0)) else ("missed win" if pub > 0 else "false promote")
        r.update(public=None if np.isnan(pub) else round(pub, 4), old_rule=old, outcome=outcome)
        out[s] = r
        print(f"{s:17s} {pub:+13.4f} | {r['gain_hol']:+.3f} {r['p_hol']:5.2f} {r['gain_extrap']:+.3f} {r['gain_fc']:+.3f} | "
              f"{'PROMOTE' if r['promote'] else 'block  '} | {'promote' if old else 'block  '}  | {outcome}  {'; '.join(r['fails'])}")
    (ROOT / "static" / "gate_retro_v1.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--retro", action="store_true")
    args = ap.parse_args()
    if args.retro:
        retro()
