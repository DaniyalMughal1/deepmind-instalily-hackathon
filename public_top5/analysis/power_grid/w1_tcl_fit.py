"""W1 power_grid: thermostatic cooling-load (TCL) population law for load (kit brief: price shifts thermostat bands,
loads switch at separate upper/lower limits, a price pulse synchronises loads and causes a later rebound, reset =
asynchronous population at reference price 0.8).  Fits a deterministic heterogeneous hysteresis population to the
true load from the price path only.  Modes: fit on all / fit on short runs (leave-E103L-out) / fit on E103L only.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/w1_tcl_fit.py <mode> <out.json>
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5/tools"))
import localeval as le  # noqa: E402

NT, NP = 16, 24


def tcl_sim(price, prm, p_init=0.8):
    s0, k, h, lt0, sg, P, base, e, lb = prm
    tau0 = np.exp(lt0)
    z = (np.arange(NT) + 0.5) / NT
    zq = np.sqrt(2) * _erfinv(2 * z - 1)
    tau = tau0 * np.exp(sg * zq)
    tau = np.repeat(tau, NP)
    a = 1.0 - np.exp(-1.0 / tau)
    ph = np.tile((np.arange(NP) + 0.5) / NP, NT)
    # initial asynchronous state at p_init: place each agent at a uniform phase of its own limit cycle
    c = s0 + k * p_init
    L, U = c - h, c + h
    L, U = min(max(L, 1e-3), 0.999), min(max(U, 2e-3), 0.9995)
    toff = tau * np.log((1 - L) / (1 - U))
    ton = tau * np.log(U / L)
    cyc = toff + ton
    tp = ph * cyc
    off = tp < toff
    th = np.where(off, 1 - (1 - L) * np.exp(-tp / tau), U * np.exp(-(tp - toff) / tau))
    m = (~off).astype(float)
    n = len(price)
    frac = np.empty(n)
    for t in range(n):
        c = s0 + k * price[t]
        L, U = c - h, c + h
        th = th + ((1.0 - m) - th) * a
        m = np.where((m > 0.5) & (th <= L), 0.0, np.where((m < 0.5) & (th >= U), 1.0, m))
        frac[t] = m.mean()
    tgt = base - e * price + P * frac
    y = np.empty(n)
    beta = 1.0 / (1.0 + np.exp(-lb))
    v = None
    for t in range(n):
        v = tgt[t] if v is None else v + (tgt[t] - v) * beta
        y[t] = v
    return y


def _erfinv(x):
    a = 0.147
    ln = np.log(1 - x * x)
    t1 = 2 / (np.pi * a) + ln / 2
    return np.sign(x) * np.sqrt(np.sqrt(t1 * t1 - ln / a) - t1)


def main():
    mode, outp = sys.argv[1], sys.argv[2]
    runs = le.load_runs("power_grid")
    sig = le.sigmas(runs)["load"]
    if mode == "all":
        tr = runs
    elif mode == "short":
        tr = [r for r in runs if r["exp"] != "E103L"]
    else:
        tr = [r for r in runs if r["exp"] == "E103L"]
    data = []
    for r in tr:
        pr = np.array([a["price_signal"] for a in r["actions"]], float)
        y = r["y"]["load"]
        ok = ~np.isnan(y)
        data.append((pr, y, ok))

    def loss(prm):
        if prm[2] <= 0.01 or prm[2] > 0.45 or prm[4] < 0 or prm[4] > 1.5:
            return 1e3
        tot, cnt = 0.0, 0
        for pr, y, ok in data:
            yh = tcl_sim(pr, prm)
            e_ = np.abs(yh - y)[ok]
            tot += np.sum(e_ / (e_ + sig * 0.3))
            cnt += ok.sum()
        return tot / cnt

    best = None
    starts = [
        [0.30, 0.20, 0.10, np.log(50), 0.3, 110, 50, 0, 1.0],
        [0.40, 0.15, 0.08, np.log(40), 0.2, 120, 50, 5, 0.5],
        [0.20, 0.25, 0.12, np.log(60), 0.4, 100, 60, 0, 1.5],
    ]
    for x0 in starts:
        res = minimize(loss, x0, method="Nelder-Mead", options={"maxiter": 900, "xatol": 1e-4, "fatol": 1e-6})
        res = minimize(loss, res.x, method="Nelder-Mead", options={"maxiter": 600, "xatol": 1e-4, "fatol": 1e-6})
        print("start", x0, "->", res.fun, list(np.round(res.x, 4)), flush=True)
        if best is None or res.fun < best.fun:
            best = res
    json.dump({"mode": mode, "loss": float(best.fun), "prm": [float(v) for v in best.x]}, open(outp, "w"))
    print("BEST", best.fun, list(best.x))


if __name__ == "__main__":
    main()
