"""R4: teacher-forced wait law fit on all local runs. W_t = a W_{t-1} + (1-a) * k * max(Q_t - q0, 0) / max(E_t, dmin),
E = EMA_tau(D) started at D0 (default 11.5). Grid over tau, q0, a; k by 1-d search. Reports sigma-scored fit (W sigma 26.66)
per run and for late rows."""
import itertools
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

runs = le.load_runs("hospital_queue")
SIG = 26.660067518719515


def wpath(Q, D, W0, a, k, q0, tau, dmin=0.5, e0=11.5):
    n = len(Q)
    W = np.empty(n)
    w, e = W0, e0
    b = 1.0 / tau
    for t in range(n):
        e = e + b * (D[t] - e)
        w = a * w + (1 - a) * k * max(Q[t] - q0, 0.0) / max(e, dmin)
        W[t] = w
    return W


def score(params):
    s, n = 0.0, 0
    per = {}
    for r in runs:
        Q, D, Wt = r["y"]["queue"], r["y"]["discharges"], r["y"]["wait_time"]
        Wp = wpath(Q, D, r["initial"]["wait_time"], *params)
        sc = 1 / (1 + np.abs(Wp - Wt) / SIG)
        per[r["exp"]] = float(np.mean(sc))
        s += sc.sum(); n += len(sc)
    return s / n, per


best = None
for a, tau, q0 in itertools.product((0.85, 0.888, 0.92, 0.95), (1, 10, 20, 30, 45, 60, 90), (0.0, 12.0, 22.66)):
    for k in np.linspace(0.6, 1.6, 21):
        sc, per = score((a, k, q0, tau))
        if best is None or sc > best[0]:
            best = (sc, (a, round(float(k), 3), q0, tau), per)
print("best", best)
for tau in (1, 10, 20, 30, 45, 60, 90):
    b2 = max(((score((best[1][0], k, best[1][2], tau))[0], k) for k in np.linspace(0.6, 1.6, 21)))
    print("tau", tau, "best k", round(b2[1], 3), "score", round(b2[0], 4))
