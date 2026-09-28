"""R6 power_grid (lane r6b): renewable-only / frequency-only variants of the govlag correction (r6b_govlag_fit.py).
Fixed-f0 grid + single/two-rate lag, fit on E103L t <= 1150 + P1 + E101A/B; E102A/B out-of-run, W1/W2 late.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6b_govlag_ren.py
"""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r6b_govlag_fit as G  # noqa: E402

SEL = G.SEL


def run(mode, f0, two):
    def full(v):
        th = np.array([f0, 4.0, 20.0, 0, 0, 0, 0], dtype=float)
        if mode == "ren":
            th[1], th[3] = v[0], v[1]
            if two:
                th[2], th[4] = v[2], v[3]
        else:
            th[1], th[5] = v[0], v[1]
            if two:
                th[2], th[6] = v[2], v[3]
        return th
    key = "renewable_share" if mode == "ren" else "frequency"

    def obj(v):
        s, _ = G.score(full(v), SEL["train"])
        return -s[key]
    v0 = [4.0, 0.05, 20.0, 0.02] if two else [6.0, 0.05]
    if mode == "freq":
        v0 = [4.0, 0.1, 20.0, 0.1] if two else [8.0, 0.2]
    res = minimize(obj, v0, method="Nelder-Mead", options={"maxiter": 2000, "xatol": 1e-4, "fatol": 1e-8})
    th = full(res.x)
    line = f"{mode} f0 {f0} two {two} v {np.round(res.x, 4).tolist()}"
    for tag in ("train", "E102", "W1", "W2", "all"):
        b, n = G.score(G.ZERO, SEL[tag]); c, _ = G.score(th, SEL[tag])
        line += f" | {tag} {c[key]-b[key]:+.4f}"
    print(line, flush=True)
    return th


if __name__ == "__main__":
    for mode in ("ren", "freq"):
        for f0 in (50.0, 50.5, 51.0):
            for two in (False, True):
                run(mode, f0, two)
