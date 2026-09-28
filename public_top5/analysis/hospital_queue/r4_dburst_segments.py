"""R4: per constant-action segment, discharges score of the base vs D x f (f = 0, 0.5, best) and the effective
treatment work E = s (1 - dg) (1 + ot). Local data only (the base is in-sample except t > 1150)."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "models/release/top5/R3/hospital_queue"
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
runs = le.load_runs("hospital_queue")
sig = le.sigmas(runs)["discharges"]
fs = np.linspace(0, 1.3, 27)
for r in runs:
    p = le.predict(BASE, r)
    U = np.array([[a[c] for c in C] for a in r["actions"]])
    s = 0
    for t in range(1, r["T"] + 1):
        if t == r["T"] or np.any(U[t] != U[s]):
            E = U[s, 0] * (1 - U[s, 2]) * (1 + U[s, 4])
            if E < 6.5 and t - s >= 8:
                d, pd = r["y"]["discharges"][s:t], p["discharges"][s:t]
                sc = [np.mean(1 / (1 + np.abs(f * pd - d) / sig)) for f in fs]
                i = int(np.argmax(sc))
                print(f"{r['exp']:5s} t{s+1:5d}-{t:5d} E={E:4.2f} u={np.round(U[s],2).tolist()} n={t-s:3d} Dmean {d.mean():4.2f} "
                      f"frac0 {np.mean(d < 0.05):.2f} pred {pd.mean():4.2f} base {sc[20]:.3f} f0 {sc[0]:.3f} f.5 {sc[10]:.3f} best f{fs[i]:.2f} {sc[i]:.3f}")
            s = t
