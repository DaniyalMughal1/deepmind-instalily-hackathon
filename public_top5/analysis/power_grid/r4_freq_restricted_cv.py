"""R4 power_grid: does the restricted-input idea carry to frequency? Frequency-only modal refits with input subsets
(pd = price+dispatch, pdi = +interconnector, pdc = +charging, full = all 4) under the same blocked CV as
r4_load_restricted_cv.py, plus OOS W1/W2 from the t <= 1150 fit, vs the joint (st2-like) refit's frequency.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r4_freq_restricted_cv.py [variants]
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_load_restricted_fit as F  # noqa: E402

le = F.le
F.COLS["pdi"] = [0, 1, 3, 4, 5, 7]


def with_obs(runs, obs):
    return [dict(r, y=dict(r["y"], load=r["y"][obs])) for r in runs]     # fit()/predict() read the 'load' slot


runs = le.load_runs("power_grid")
sig = le.sigmas(runs)["frequency"]
fr = with_obs(runs, "frequency")
variants = sys.argv[1].split(",") if len(sys.argv) > 1 else ["pd", "pdi", "full"]
folds = [("E103L", a, b) for a, b in [(1, 300), (301, 600), (601, 800), (801, 971), (972, 1150)]]
folds += [(r["exp"], None, None) for r in runs if r["exp"] != "E103L"]
acc = {v: [] for v in variants}
for exp, a, b in folds:
    train = []
    for r in fr:
        if r["exp"] == exp and a is None:
            continue
        if r["exp"] == exp:
            train.append(dict(r, y={k: np.where((r["t"] >= a) & (r["t"] <= b), np.nan, v) for k, v in r["y"].items()}))
        else:
            train.append(r)
    test = [r for r in fr if r["exp"] == exp][0]
    m = ~np.isnan(test["y"]["load"]) & (test["t"] <= 1150)
    if a is not None:
        m &= (test["t"] >= a) & (test["t"] <= b)
    line = f"{exp} {a}-{b} n{m.sum():4d}"
    for v in variants:
        s = 1 / (1 + np.abs(F.predict(F.fit(train, 1150, F.COLS[v]), test["actions"])[m] - test["y"]["load"][m]) / sig)
        acc[v].append(s)
        line += f" | {v} {s.mean():.4f}"
    print(line, flush=True)
print("POOLED " + " ".join(f"{v} {np.mean(np.concatenate(acc[v])):.4f}" for v in variants) + "  (joint st2-like CV freq = 0.7887)")
r = [x for x in fr if x["exp"] == "E103L"][0]
pb = le.predict(F.BASE, [x for x in runs if x["exp"] == "E103L"][0])["frequency"]
for v in variants:
    pv = F.predict(F.fit(fr, 1150, F.COLS[v]), r["actions"])
    print(v, " ".join(f"{tag} st2 {np.mean(1 / (1 + np.abs(pb[mm] - r['y']['load'][mm]) / sig)):.4f} cand {np.mean(1 / (1 + np.abs(pv[mm] - r['y']['load'][mm]) / sig)):.4f}"
                      for tag, mm in (("W1", (r["t"] > 1150) & (r["t"] <= 1325)), ("W2", r["t"] > 1325))))
