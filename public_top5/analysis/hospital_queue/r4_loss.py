"""R4: empirical door loss vs queue from the stock-flow identity on local rows. N = dQ + D (net admissions),
loss = 11.48 + el - N. Prints per Q bin (previous-step queue) and elective group: mean / q25 / q75 of loss and N."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

runs = le.load_runs("hospital_queue")
rows = []
for r in runs:
    Q, D = r["y"]["queue"], r["y"]["discharges"]
    Qp = np.r_[r["initial"]["queue"], Q[:-1]]
    el = np.array([a["elective_scheduling"] for a in r["actions"]])
    N = Q - Qp + D
    for t in range(2, r["T"]):
        rows.append((Qp[t], el[t], N[t], 11.48 + el[t] - N[t]))
A = np.array(rows)
bins = [0, 40, 60, 90, 120, 150, 180, 210, 240, 270, 290, 305, 315, 325, 340]
for grp, m0 in (("el=0", A[:, 1] == 0), ("0<el<=6", (A[:, 1] > 0) & (A[:, 1] <= 6)), ("el>=14", A[:, 1] >= 14)):
    print(grp)
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = m0 & (A[:, 0] >= lo) & (A[:, 0] < hi)
        if m.sum() < 4:
            continue
        L = A[m, 3]
        print(f"  Q[{lo:3d},{hi:3d}) n={m.sum():4d} loss mean {L.mean():6.2f} q25 {np.quantile(L,.25):6.2f} q75 {np.quantile(L,.75):6.2f} max {L.max():6.2f} | N mean {A[m,2].mean():6.2f} el {A[m,1].mean():5.1f}")
