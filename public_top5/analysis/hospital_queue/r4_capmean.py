"""R4: MEAN service-capacity law (for Little-law use, not for the D point forecast). Least squares on saturated segment
means (true Q > 60 before and at the step, step >= 6 in the segment): C = s * g(dg) * (1 + b(dg) * ot), g piecewise linear
on (0.1, 0.25, 0.4, 0.75), flat extrapolation to 0.8; b linear from b0 (dg <= 0.4) to b1 (dg >= 0.75)."""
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


def cap(par, s, dg, ot):
    g = np.interp(dg, KN, par[:4])
    b = np.interp(dg, [0.4, 0.75], par[4:6])
    return s * g * (1 + b * ot)


segs = []
for r in runs:
    U = np.array([[a[c] for c in C] for a in r["actions"]])
    Q = r["y"]["queue"]; D = r["y"]["discharges"]
    Qp = np.r_[r["initial"]["queue"], Q[:-1]]
    s = 0
    for t in range(1, r["T"] + 1):
        if t == r["T"] or np.any(U[t] != U[s]):
            idx = np.arange(s + 5, t)
            idx = idx[(Q[idx] > 60) & (Qp[idx] > 60)]
            if len(idx) >= 8:
                segs.append((r["exp"], s + 1, t, U[s], float(D[idx].mean()), len(idx)))
            s = t
X = np.array([x[3] for x in segs]); y = np.array([x[4] for x in segs]); w = np.sqrt([x[5] for x in segs])
res = least_squares(lambda p: w * (cap(p, X[:, 0], X[:, 2], X[:, 4]) - y), [0.45, 0.58, 0.51, 0.36, 1.0, 0.3], bounds=([0] * 4 + [-1, -1], [2] * 4 + [3, 3]))
par = res.x
print("par g(0.1,0.25,0.4,0.75)", np.round(par[:4], 3).tolist(), "b0,b1", np.round(par[4:], 3).tolist())
for (ex, a, b, u, dm, n), c in zip(segs, cap(par, X[:, 0], X[:, 2], X[:, 4])):
    print(f"  {ex:5s} t{a:5d}-{b:5d} u={np.round(u,2).tolist()} n={n:3d} D {dm:5.2f} law {c:5.2f} ratio {dm / c:4.2f}")
json.dump({"g_knots": KN, "g": par[:4].tolist(), "b": par[4:].tolist()}, open(HERE / "r4_capmean.json", "w"))
