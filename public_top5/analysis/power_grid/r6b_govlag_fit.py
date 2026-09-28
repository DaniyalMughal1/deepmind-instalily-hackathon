"""R6 power_grid (lane r6b): post-dispatch governor-lag correction ("govlag").

Mechanism (brief: conventional governors respond to frequency with finite response times and output limits): while
reserve dispatch over-supplies the grid (model frequency above f0), conventional output backs down; when the dispatch
is withdrawn the conventional fleet lags, so for ~5-25 steps the renewable share of delivered generation is elevated
and the frequency dips below the settled path. Local residuals of R5 after every dispatch withdrawal show exactly
this (renewable +0.09..+0.14 at the first step, frequency -0.2..-0.4 Hz) with the size ordered by the over-frequency
held during the dispatch (E102A/B 52 Hz, t 802 52.2 Hz, t 1326 51.1 Hz, pulses at ~50 Hz: none).
State: x_t = max(f_in_t - f0, 0) * d_t / 150 (f_in = incoming frequency forecast, d = reserve_dispatch),
g_t = two-rate lag of x (g_t = max(x_t, a g_{t-1}) per rate), deficit D_t = g_t - x_t >= 0 (zero at onset and in holds).
renewable += kr1 D1 + kr2 D2 ; frequency -= kf1 D1 + kf2 D2 (D1 fast, D2 slow).
Fit on E103L t <= 1150 + P1 + E101A/B (E102A/B held out as out-of-run, W1/W2 as late), direct score objective.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6b_govlag_fit.py [--all]
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

BASE = "models/release/top5/R5/power_grid"
runs = le.load_runs("power_grid")
sig = le.sigmas(runs)
P = {r["run_id"]: le.predict(BASE, r) for r in runs}


def lagdef(x, a):
    g = np.empty_like(x)
    s = 0.0
    for i, v in enumerate(x):
        s = max(v, a * s)
        g[i] = s
    return g - x


def corr(th, r, p):
    f0, t1, t2, kr1, kr2, kf1, kf2 = th
    d = np.array([a["reserve_dispatch"] for a in r["actions"]], dtype=float)
    x = np.maximum(p["frequency"] - f0, 0.0) * np.clip(d / 150.0, 0, 1)
    D1 = lagdef(x, np.exp(-1.0 / max(t1, 0.5)))
    D2 = lagdef(x, np.exp(-1.0 / max(t2, 0.5)))
    return p["renewable_share"] + kr1 * D1 + kr2 * D2, p["frequency"] - kf1 * D1 - kf2 * D2


def score(th, sel):
    acc = {"renewable_share": [], "frequency": []}
    for r in runs:
        p = P[r["run_id"]]
        m = sel(r) & ~np.isnan(r["y"]["frequency"])
        if not m.any():
            continue
        rn, fq = corr(th, r, p)
        acc["renewable_share"].append(1 / (1 + np.abs(rn[m] - r["y"]["renewable_share"][m]) / sig["renewable_share"]))
        acc["frequency"].append(1 / (1 + np.abs(fq[m] - r["y"]["frequency"][m]) / sig["frequency"]))
    return {k: float(np.mean(np.concatenate(v))) for k, v in acc.items()}, sum(len(np.concatenate(v)) for v in acc.values()) // 2


SEL = {"train": lambda r: (r["exp"] in ("E103L", "P1", "E101A", "E101B")) & (r["t"] <= 1150),
       "E102": lambda r: np.full(r["T"], r["exp"].startswith("E102")),
       "W1": lambda r: (r["exp"] == "E103L") & (r["t"] > 1150) & (r["t"] <= 1325),
       "W2": lambda r: (r["exp"] == "E103L") & (r["t"] > 1325),
       "all": lambda r: np.full(r["T"], True)}
TH0 = np.array([50.5, 4.0, 20.0, 0.05, 0.02, 0.1, 0.1])
ZERO = np.array([50.5, 4.0, 20.0, 0, 0, 0, 0])
if __name__ == "__main__":
    fit_sel = SEL["all"] if "--all" in sys.argv else SEL["train"]

    def obj(th):
        s, _ = score(th, fit_sel)
        return -(s["renewable_share"] + s["frequency"])
    best = None
    for f0 in (50.3, 50.6, 50.9):
        th0 = TH0.copy(); th0[0] = f0
        res = minimize(obj, th0, method="Nelder-Mead", options={"maxiter": 3000, "xatol": 1e-4, "fatol": 1e-7})
        if best is None or res.fun < best.fun:
            best = res
    th = best.x
    print("theta f0 %.3f t1 %.2f t2 %.2f kr1 %.4f kr2 %.4f kf1 %.4f kf2 %.4f" % tuple(th))
    for tag, s in SEL.items():
        b, n = score(ZERO, s)
        c, _ = score(th, s)
        print(f"{tag:6s} n{n:5d} ren R5 {b['renewable_share']:.4f} -> {c['renewable_share']:.4f} ({c['renewable_share']-b['renewable_share']:+.4f}) | "
              f"freq R5 {b['frequency']:.4f} -> {c['frequency']:.4f} ({c['frequency']-b['frequency']:+.4f}) | sys {(c['renewable_share']-b['renewable_share']+c['frequency']-b['frequency'])/3:+.4f}")
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(json.dumps([float(v) for v in th]))
