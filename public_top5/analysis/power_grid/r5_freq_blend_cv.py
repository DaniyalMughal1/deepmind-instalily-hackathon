"""R5 power_grid: fair blend check freq = (1-w) * joint + w * fullL, both held out on the same folds as
r5_freq_ll_cv.py (joint = r4_joint_cv.fit_joint, the st2-like refit), and on the OOS late rows (t <= 1150 fits;
there the joint side is R4's own st2 frequency, which was fit on t <= 1150).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_freq_blend_cv.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_joint_cv as J  # noqa: E402
import r5_freq_loadlaw_fit as G  # noqa: E402

F, le, runs, sf = G.F, G.le, G.runs, G.sf
W = [0.0, 0.3, 0.5, 0.7, 1.0]
fl = F.fit(runs, 1150, F.COLS["pd"])
acc = {w: [] for w in W}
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
    fm = G.fit(train, 1150, *G.VAR["fullL"], fl)
    for r in [x for x in runs if x["exp"].startswith(key)]:
        m = ~np.isnan(r["y"]["frequency"]) & (r["t"] <= 1150)
        if blk is not None:
            m &= (r["t"] >= blk[0]) & (r["t"] <= blk[1])
        pj = J.predict_joint(fj, r["actions"])["frequency"][m]
        pl = G.predict(fm, fl, r["actions"])[m]
        for w in W:
            acc[w].append(1 / (1 + np.abs((1 - w) * pj + w * pl - r["y"]["frequency"][m]) / sf))
    print(key, " ".join(f"w{w} {np.mean(acc[w][-1]):.4f}" for w in W), flush=True)
print("POOLED CV", " ".join(f"w{w} {np.mean(np.concatenate(acc[w])):.4f}" for w in W), flush=True)
fm = G.fit(runs, 1150, *G.VAR["fullL"], fl)
r = [x for x in runs if x["exp"] == "E103L"][0]
pb = le.predict(G.R4, r)["frequency"]
pl = G.predict(fm, fl, r["actions"])
for tag, m in (("W1", (r["t"] > 1150) & (r["t"] <= 1325)), ("W2", r["t"] > 1325), ("late", r["t"] > 1150)):
    print(tag, " ".join(f"w{w} {np.mean(1 / (1 + np.abs((1 - w) * pb[m] + w * pl[m] - r['y']['frequency'][m]) / sf)):.4f}" for w in W))
