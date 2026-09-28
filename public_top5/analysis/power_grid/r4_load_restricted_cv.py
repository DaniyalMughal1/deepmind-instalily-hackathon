"""R4 power_grid: blocked cross-validation of the restricted-input load refit (see r4_load_restricted_fit.py).

Folds: E103L blocks [1,300], [301,600], [601,800], [801,971], [972,1150] (weight 0 in the fit, rollout continues
through them) and each short run held out whole. W1/W2 are always excluded from training here (tmax 1150).
Scores each variant's held-out load against st2 (R3 base) on the same rows (st2 itself was fit on all t <= 1150, so
its held-out numbers are in-sample: the comparison is biased toward st2).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r4_load_restricted_cv.py
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_load_restricted_fit as F  # noqa: E402

le = F.le
runs = le.load_runs("power_grid")
sig = le.sigmas(runs)["load"]
base = {r["run_id"]: le.predict(F.BASE, r)["load"] for r in runs}
long = [r for r in runs if r["exp"] == "E103L"][0]
folds = [("E103L", a, b) for a, b in [(1, 300), (301, 600), (601, 800), (801, 971), (972, 1150)]]
folds += [(r["exp"], None, None) for r in runs if r["exp"] != "E103L"]
variants = sys.argv[1].split(",") if len(sys.argv) > 1 else ["p", "pd", "full"]
tot = {v: [] for v in variants}
totb = []
for exp, a, b in folds:
    train = []
    for r in runs:
        if r["exp"] == exp and a is None:
            continue
        if r["exp"] == exp:
            rr = dict(r, y={k: np.where((r["t"] >= a) & (r["t"] <= b), np.nan, v) for k, v in r["y"].items()})
            train.append(rr)
        else:
            train.append(r)
    test = [r for r in runs if r["exp"] == exp][0]
    m = ~np.isnan(test["y"]["load"]) & (test["t"] <= 1150)
    if a is not None:
        m &= (test["t"] >= a) & (test["t"] <= b)
    y = test["y"]["load"]
    sb = 1 / (1 + np.abs(base[test["run_id"]][m] - y[m]) / sig)
    totb.append(sb)
    line = f"{exp} {a}-{b} n{m.sum():4d} st2 {sb.mean():.4f}"
    for v in variants:
        fm = F.fit(train, 1150, F.COLS[v])
        sv = 1 / (1 + np.abs(F.predict(fm, test["actions"])[m] - y[m]) / sig)
        tot[v].append(sv)
        line += f" | {v} {sv.mean():.4f}"
    print(line, flush=True)
print("POOLED st2 %.4f " % np.mean(np.concatenate(totb)) + " ".join(f"{v} {np.mean(np.concatenate(tot[v])):.4f}" for v in variants))
