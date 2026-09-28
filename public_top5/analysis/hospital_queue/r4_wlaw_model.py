"""R4: Little-law wait computed from the BASE model's own queue and discharges (not teacher-forced).
W_t = a W_{t-1} + (1-a) k max(Q_t - FL, 0) / max(E_t, dmin), E = EMA_tau(D) (E_0 = e0). Local W score per run, all
rows and t > 1150 (late = only out-of-sample rows), vs the base W. Also teacher-forced (true Q, D) for reference."""
import itertools
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

BASE = "models/release/top5/R3/hospital_queue"
runs = le.load_runs("hospital_queue")
sig = le.sigmas(runs)
SIG = sig["wait_time"]
FL = 22.66386785888851
P = {r["run_id"]: le.predict(BASE, r) for r in runs}


def wpath(Q, D, W0, a, k, tau, dmin=0.5, e0=11.5, q0=FL):
    n = len(Q)
    W = np.empty(n)
    w, e = W0, e0
    b = 1.0 / tau
    for t in range(n):
        e = e + b * (D[t] - e)
        w = a * w + (1 - a) * k * max(Q[t] - q0, 0.0) / max(e, dmin)
        W[t] = w
    return W


def evaluate(a, k, tau, src="model", dmin=0.5):
    tot, late, n, nl, per = 0.0, 0.0, 0, 0, {}
    for r in runs:
        p = P[r["run_id"]]
        Q, D = (p["queue"], p["discharges"]) if src == "model" else (r["y"]["queue"], r["y"]["discharges"])
        Wp = wpath(Q, D, r["initial"]["wait_time"], a, k, tau, dmin)
        sc = 1 / (1 + np.abs(Wp - r["y"]["wait_time"]) / SIG)
        per[r["exp"]] = round(float(sc.mean()), 4)
        tot += sc.sum(); n += len(sc)
        L = r["t"] > 1150
        late += sc[L].sum(); nl += L.sum()
    return tot / n, late / max(nl, 1), per


def base_scores():
    tot, late, n, nl, per = 0.0, 0.0, 0, 0, {}
    for r in runs:
        sc = 1 / (1 + np.abs(P[r["run_id"]]["wait_time"] - r["y"]["wait_time"]) / SIG)
        per[r["exp"]] = round(float(sc.mean()), 4)
        tot += sc.sum(); n += len(sc)
        L = r["t"] > 1150
        late += sc[L].sum(); nl += L.sum()
    return tot / n, late / max(nl, 1), per


if __name__ == "__main__":
    print("base", base_scores())
    res = []
    for a, tau, k in itertools.product((0.888, 0.92, 0.95), (10, 20, 30, 45, 60), np.linspace(0.9, 1.5, 13)):
        s_all, s_late, per = evaluate(a, float(k), tau)
        res.append((s_all, s_late, a, tau, round(float(k), 3), per))
    res.sort(key=lambda x: -x[0])
    for x in res[:8]:
        print("model-src all-best", [round(v, 4) if isinstance(v, float) else v for v in x[:5]], x[5])
    res.sort(key=lambda x: -x[1])
    for x in res[:5]:
        print("model-src late-best", [round(v, 4) if isinstance(v, float) else v for v in x[:5]], x[5])
    print("teacher (0.92,1.2,30)", evaluate(0.92, 1.2, 30, "truth"))
