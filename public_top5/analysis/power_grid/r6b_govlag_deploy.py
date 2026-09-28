"""R6 power_grid (lane r6b): deploy numbers for the renewable-only govlag layer (single rate, f0 = 50.0 Hz).
Prints the held-out fit (train = E103L t <= 1150 + P1 + E101A/B) next to an all-rows fit; the deployed layer uses the
held-out fit (validated out-of-run on E102A/B and late on W2).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6b_govlag_deploy.py
"""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r6b_govlag_fit as G  # noqa: E402

for tag in ("train", "all"):
    def obj(v):
        s, _ = G.score(np.array([50.0, v[0], 20.0, v[1], 0, 0, 0]), G.SEL[tag])
        return -s["renewable_share"]
    res = minimize(obj, [6.0, 0.06], method="Nelder-Mead", options={"maxiter": 2000, "xatol": 1e-5, "fatol": 1e-9})
    th = np.array([50.0, res.x[0], 20.0, res.x[1], 0, 0, 0])
    line = f"fit on {tag}: tau {res.x[0]:.3f} k {res.x[1]:.4f}"
    for s in ("train", "E102", "W1", "W2", "all"):
        b, n = G.score(G.ZERO, G.SEL[s]); c, _ = G.score(th, G.SEL[s])
        line += f" | {s} ren {c['renewable_share']-b['renewable_share']:+.4f}"
    print(line)
