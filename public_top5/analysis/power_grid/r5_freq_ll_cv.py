"""R5 power_grid: leave-one-experiment-out CV for the short runs (E101 A+B, E102 A+B, P1) and a blocked E103L fold
(t 601-971 held out), fullL vs full vs R4 frequency, plus a 50/50 blend of fullL with R4 on the OOS late rows.
Load column: the t <= 1150 pd fit (the short runs are in its training rows, a small leak).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_freq_ll_cv.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r5_freq_loadlaw_fit as G  # noqa: E402

F, le, runs, sf = G.F, G.le, G.runs, G.sf
fl = F.fit(runs, 1150, F.COLS["pd"])
base = {r["run_id"]: le.predict(G.R4, r)["frequency"] for r in runs}
folds = [("E101", None), ("E102", None), ("P1", None), ("E103L", (601, 971))]
acc = {"R4": [], "full": [], "fullL": [], "blend": []}
for key, blk in folds:
    train = []
    for r in runs:
        if blk is None and r["exp"].startswith(key):
            continue
        if blk is not None and r["exp"] == key:
            train.append(dict(r, y={k: np.where((r["t"] >= blk[0]) & (r["t"] <= blk[1]), np.nan, v) for k, v in r["y"].items()}))
        else:
            train.append(r)
    tests = [r for r in runs if r["exp"].startswith(key)]
    fms = {v: G.fit(train, 1150, *G.VAR[v], fl) for v in ("full", "fullL")}
    line = key
    for r in tests:
        m = ~np.isnan(r["y"]["frequency"]) & (r["t"] <= 1150)
        if blk is not None:
            m &= (r["t"] >= blk[0]) & (r["t"] <= blk[1])
        y = r["y"]["frequency"][m]
        pr = {"R4": base[r["run_id"]][m]}
        for v, fm in fms.items():
            pr[v] = G.predict(fm, fl, r["actions"])[m]
        pr["blend"] = 0.5 * pr["R4"] + 0.5 * pr["fullL"]
        for v, p in pr.items():
            s = 1 / (1 + np.abs(p - y) / sf)
            acc[v].append(s)
            line += f" | {v} {s.mean():.4f}"
    print(line, flush=True)
print("POOLED", " ".join(f"{v} {np.mean(np.concatenate(a)):.4f}" for v, a in acc.items()))
