"""W1 power_grid: differential-evolution fit of the TCL population law (w1_tcl_fit.tcl_sim) on post-price-up windows
(price rises >= 0.5 to >= 1.2, next H=100 steps while price stays >= 1.2) plus all rows at 0.3 weight.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/w1_tcl_defit.py <all|short|e103> <out.json>"""
import json, sys
from pathlib import Path
import numpy as np
from scipy.optimize import differential_evolution
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import w1_tcl_fit as W  # noqa: E402
import localeval as le  # noqa: E402


def win(pr, H=100):
    g = np.zeros(len(pr), bool); last = -10 ** 9
    for t in range(1, len(pr)):
        if pr[t] - pr[t - 1] >= 0.5 and pr[t] >= 1.2:
            last = t
        if pr[t] < 1.2:
            last = -10 ** 9
        if t - last < H:
            g[t] = True
    return g


mode, outp = sys.argv[1], sys.argv[2]
runs = le.load_runs("power_grid"); sig = le.sigmas(runs)["load"] / 5
tr = runs if mode == "all" else [r for r in runs if (r["exp"] != "E103L") == (mode == "short")]
data = []
for r in tr:
    pr = np.array([a["price_signal"] for a in r["actions"]], float); y = r["y"]["load"]; ok = ~np.isnan(y)
    wt = np.where(win(pr), 1.0, 0.3) * ok
    data.append((pr, np.nan_to_num(y), wt))


def loss(prm):
    tot = den = 0.0
    for pr, y, wt in data:
        yh = np.maximum(W.tcl_sim(pr, prm), 63.0)
        tot += np.sum(wt * (1 - 1 / (1 + np.abs(yh - y) / sig))); den += wt.sum()
    return tot / den


bounds = [(0.05, 0.7), (0.02, 0.45), (0.02, 0.3), (np.log(15), np.log(150)), (0.0, 1.0), (30, 200), (20, 90), (-20, 30), (-2, 4)]
res = differential_evolution(loss, bounds, maxiter=40, popsize=12, seed=int(sys.argv[3]) if len(sys.argv) > 3 else 1, tol=1e-7, polish=False)
json.dump({"mode": mode, "loss": float(res.fun), "prm": [float(v) for v in res.x]}, open(outp, "w"))
print("BEST", mode, res.fun, [round(float(v), 4) for v in res.x])
