"""R5: per constant-action segment of every local run: action, span, truth vs base means (W/Q/D) and per-observable
score of the base (local sigmas). Base default = R4 public-max folder."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "models/release/top5/R4/hospital_queue"
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
runs = le.load_runs("hospital_queue")
sig = le.sigmas(runs)
for r in runs:
    p = le.predict(BASE, r)
    U = np.array([[a[c] for c in C] for a in r["actions"]])
    print("==", r["exp"], r["T"], "init", {k: round(v, 2) for k, v in r["initial"].items()})
    s = 0
    for t in range(1, r["T"] + 1):
        if t == r["T"] or np.any(U[t] != U[s]):
            idx = np.arange(s, t)
            y = {o: r["y"][o][idx] for o in sig}
            sc = {o: float(np.nanmean(1 / (1 + np.abs(p[o][idx] - y[o]) / sig[o]))) for o in sig}
            print(f"t{s+1:5d}-{t:5d} u=" + ",".join(f"{v:.2f}" for v in U[s]) +
                  " | W %6.1f/%6.1f Q %6.1f/%6.1f D %5.2f/%5.2f | sc %.2f %.2f %.2f | end W %6.1f/%6.1f Q %6.1f/%6.1f" % (
                      np.nanmean(y["wait_time"]), p["wait_time"][idx].mean(), np.nanmean(y["queue"]), p["queue"][idx].mean(),
                      np.nanmean(y["discharges"]), p["discharges"][idx].mean(), sc["wait_time"], sc["queue"], sc["discharges"],
                      y["wait_time"][-1], p["wait_time"][idx][-1], y["queue"][-1], p["queue"][idx][-1]))
            s = t
