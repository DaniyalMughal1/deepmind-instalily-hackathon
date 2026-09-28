"""R5 power_grid: does frequency follow the load imbalance? st2's frequency is consistent with st2's own (joint) load;
R4 replaced load by the pg_load_pd demand law but left frequency on st2's implicit load. Test
freq_new = freq_R4 - k * (load_pd - load_st2) [optionally EMA-lagged], k fit by score on t <= 1150, scored on all rows,
late rows (W1 1151-1325, W2 > 1325) with the OOS pd fit (t <= 1150) as well as the deploy pd.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_freq_imbalance.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_load_restricted_fit as F  # noqa: E402

le = F.le
R3, R4 = "models/release/top5/R3/power_grid", "models/release/top5/R4/power_grid"
runs = le.load_runs("power_grid")
sig = le.sigmas(runs)
sf, sl = sig["frequency"], sig["load"]
oos = F.fit(runs, 1150, F.COLS["pd"])


def ema(x, a):
    if a <= 0:
        return x
    y = np.empty_like(x); s = x[0]
    for i, v in enumerate(x):
        s = a * s + (1 - a) * v; y[i] = s
    return y


rows = []
for r in runs:
    p3, p4 = le.predict(R3, r), le.predict(R4, r)
    rows.append(dict(r=r, l3=p3["load"], l4=p4["load"], lo=F.predict(oos, r["actions"]), f=p4["frequency"],
                     yl=r["y"]["load"], yf=r["y"]["frequency"], t=r["t"], exp=r["exp"]))
E = lambda k: np.concatenate([x[k] for x in rows])
fe, le3, le4 = E("f") - E("yf"), E("l3") - E("yl"), E("l4") - E("yl")
t = E("t")
print("corr(freq_err, load_err_st2) %.3f  slope %.4f ; corr(freq_err, load_err_pd) %.3f" % (
    np.corrcoef(fe, le3)[0, 1], np.polyfit(le3, fe, 1)[0], np.corrcoef(fe, le4)[0, 1]))
yl, yf = E("yl"), E("yf")
print("truth slope freq~load (pooled) %.4f" % np.polyfit(yl, yf, 1)[0])


def score(k, a, which, sel):
    out = []
    for x in rows:
        d = x[which] - x["l3"]
        fn = x["f"] - k * ema(d, a)
        m = sel(x)
        out.append(1 / (1 + np.abs(fn[m] - x["yf"][m]) / sf))
    return float(np.mean(np.concatenate(out)))


sels = {"all": lambda x: np.ones(len(x["t"]), bool), "in": lambda x: x["t"] <= 1150,
        "W1": lambda x: (x["t"] > 1150) & (x["t"] <= 1325), "W2": lambda x: x["t"] > 1325,
        "late": lambda x: x["t"] > 1150, "short": lambda x: np.full(len(x["t"]), x["exp"] != "E103L"),
        "Ein": lambda x: (x["t"] <= 1150) & (x["exp"] == "E103L")}
base = {s: score(0, 0, "l4", f) for s, f in sels.items()}
print("base", {s: round(v, 4) for s, v in base.items()})
for a in (0.0, 0.3, 0.6, 0.8):
    for k in (0.005, 0.01, 0.015, 0.02, 0.025, 0.03):
        line = f"a{a:.1f} k{k:.3f}"
        for which in ("l4", "lo"):
            line += f" | {which} " + " ".join(f"{s} {score(k, a, which, f) - base[s]:+.4f}" for s, f in sels.items())
        print(line, flush=True)
