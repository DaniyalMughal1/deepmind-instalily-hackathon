"""R4: base-model settled levels on constant holds (model-only). Prints Q/D/W at t=300 and t=1500 of a hold that
starts from the r equilibrium (100 r steps first), for a grid of actions, next to simple physics references
(Little: 1.08*Q/D)."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

FOLDER = sys.argv[1] if len(sys.argv) > 1 else "models/release/top5/R3/hospital_queue"
mod = le.load(FOLDER)
R = {"staffing": 20.0, "elective_scheduling": 0.0, "diagnostic_allocation": 0.4, "urgent_priority": 0.6,
     "overtime": 0.0, "followup_capacity": 1.0}
init = {"wait_time": 3.5, "queue": 50.0, "discharges": 11.8}
grid = []
for s in (2.0, 5.0, 10.0, 15.0, 20.0):
    for el in (0.0, 5.0, 10.0, 20.0):
        for dg in (0.1, 0.25, 0.4, 0.6, 0.8):
            for ot in (0.0, 1.0):
                grid.append(dict(R, staffing=s, elective_scheduling=el, diagnostic_allocation=dg, overtime=ot))
print("   s    el    dg  ot |   Q300   D300   W300 |  Q1500  D1500  W1500  Little1500")
for a in grid:
    acts = [dict(R)] * 100 + [dict(a)] * 1500
    p = mod.predict(dict(init), acts, {})
    q = np.array([x["queue"] for x in p]); d = np.array([x["discharges"] for x in p]); w = np.array([x["wait_time"] for x in p])
    i1, i2 = 100 + 299, 100 + 1499
    print(f"{a['staffing']:4.0f} {a['elective_scheduling']:5.0f} {a['diagnostic_allocation']:5.2f} {a['overtime']:3.0f} |"
          f" {q[i1]:6.1f} {d[i1]:6.2f} {w[i1]:6.1f} | {q[i2]:6.1f} {d[i2]:6.2f} {w[i2]:6.1f}  {1.08*q[i2]/max(d[i2],0.1):7.1f}")
