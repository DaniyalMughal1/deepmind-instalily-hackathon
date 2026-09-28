"""R4: capacity-law refit that also uses capacity-limited RISING segments (queue growing while D < arrivals, e.g.
E103L t847-861 s20 dg0.75 ot0, Q 26 -> 87) and tries an urgent-priority factor to separate the pulse (up ~1, ot ~1)
from high-dg / no-overtime rows. Forms:
  F0  s g(dg) (1 + b(dg) ot)                         (r4_capmean.json form)
  F1  s g(dg) (1 + b(dg) ot) (1 - k (up - 0.6)+)     (urgent priority above r costs capacity)
Prints parameters and per-segment ratios; writes r4_capmean2.json (F1) and r4_capmean2_f0.json (F0 refit, used by r4_dcap)."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
KN = [0.1, 0.25, 0.4, 0.75]
runs = le.load_runs("hospital_queue")
segs = []
for r in runs:
    U = np.array([[a[c] for c in C] for a in r["actions"]])
    Q = r["y"]["queue"]; D = r["y"]["discharges"]
    Qp = np.r_[r["initial"]["queue"], Q[:-1]]
    s = 0
    for t in range(1, r["T"] + 1):
        if t == r["T"] or np.any(U[t] != U[s]):
            idx = np.arange(s + 5, t)
            arr = 11.48 + U[s, 1]
            rising = (Q[t - 1] - Q[s + 4] > 2.0 * (t - s - 5)) if t - s > 6 else False
            sel = idx[(Q[idx] > 60) & (Qp[idx] > 60)] if not rising else idx
            if len(sel) >= 8 and (D[sel].mean() < arr - 1.0 or not rising):
                segs.append((r["exp"], s + 1, t, U[s], float(D[sel].mean()), len(sel), bool(rising)))
            s = t
X = np.array([x[3] for x in segs]); y = np.array([x[4] for x in segs]); w = np.sqrt([x[5] for x in segs])


def f0(p, X):
    return X[:, 0] * np.interp(X[:, 2], KN, p[:4]) * (1 + np.interp(X[:, 2], [0.4, 0.75], p[4:6]) * X[:, 4])


def f1(p, X):
    return f0(p, X) * (1 - p[6] * np.maximum(X[:, 3] - 0.6, 0))


for name, fn, x0, lb, ub in (("F0", f0, [0.45, 0.58, 0.51, 0.3, 1.0, 0.3], [0] * 4 + [-1, -1], [2] * 4 + [3, 3]),
                             ("F1", f1, [0.45, 0.58, 0.51, 0.36, 1.0, 1.0, 1.0], [0] * 4 + [-1, -1, 0], [2] * 4 + [3, 3, 2.5])):
    res = least_squares(lambda p: w * (fn(p, X) - y), x0, bounds=(lb, ub))
    pr = fn(res.x, X)
    print(name, "params", np.round(res.x, 3).tolist(), "wRMS", round(float(np.sqrt(np.mean((w * (pr - y)) ** 2) / np.mean(w ** 2))), 3))
    for (ex, a, b, u, dm, n, ris), c in zip(segs, pr):
        if abs(dm / c - 1) > 0.12:
            print(f"   {ex:5s} t{a:5d}-{b:5d} u={np.round(u, 2).tolist()} n={n:3d} rising={ris} D {dm:5.2f} law {c:5.2f} ratio {dm / c:4.2f}")
    if name == "F0":
        json.dump({"g_knots": KN, "g": res.x[:4].tolist(), "b": res.x[4:6].tolist()}, open(HERE / "r4_capmean2_f0.json", "w"))
    if name == "F1":
        json.dump({"g_knots": KN, "g": res.x[:4].tolist(), "b": res.x[4:6].tolist(), "k_up": float(res.x[6])}, open(HERE / "r4_capmean2.json", "w"))
