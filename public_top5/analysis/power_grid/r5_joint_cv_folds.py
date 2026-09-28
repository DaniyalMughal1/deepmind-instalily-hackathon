"""R5 power_grid: fair baseline for r5_freq_ll_cv.py - the st2-like JOINT refit (r4_joint_cv.fit_joint) held out on
the same folds (E101, E102, P1, E103L 601-971), frequency score. R4's own numbers on those folds are in-sample.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_joint_cv_folds.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_joint_cv as J  # noqa: E402

le = J.le
runs = le.load_runs("power_grid")
sf = le.sigmas(runs)["frequency"]
acc = []
for key, blk in [("E101", None), ("E102", None), ("P1", None), ("E103L", (601, 971))]:
    train = []
    for r in runs:
        if blk is None and r["exp"].startswith(key):
            continue
        if blk is not None and r["exp"] == key:
            train.append(dict(r, y={k: np.where((r["t"] >= blk[0]) & (r["t"] <= blk[1]), np.nan, v) for k, v in r["y"].items()}))
        else:
            train.append(r)
    fj = J.fit_joint(train, 1150)
    line = key
    for r in [x for x in runs if x["exp"].startswith(key)]:
        m = ~np.isnan(r["y"]["frequency"]) & (r["t"] <= 1150)
        if blk is not None:
            m &= (r["t"] >= blk[0]) & (r["t"] <= blk[1])
        s = 1 / (1 + np.abs(J.predict_joint(fj, r["actions"])["frequency"][m] - r["y"]["frequency"][m]) / sf)
        acc.append(s)
        line += f" | joint {s.mean():.4f}"
    print(line, flush=True)
print("POOLED joint", round(float(np.mean(np.concatenate(acc))), 4))
