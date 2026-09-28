"""R6 power_grid (lane r6b): frequency law with a LINEAR charging term (drops the charging^2 column that creates the
+0.3..0.4 Hz hump at charging 0.5). Variant linL = st2 phi columns [p, d, c, i, p^2, d^2, i^2] + load law. Same OOS
protocol as r6b_freq_nochg_fit.py (fit t <= 1150; in / W1 / W2 / short vs the R5-like 0.5 st2 + 0.5 fullL blend).
Also reports the settled charging response of the fitted law (r hold, charging 0 / 0.5 / 1).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6b_freq_linchg_fit.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r6b_freq_nochg_fit as N  # noqa: E402

G, F, le, runs, sf = N.G, N.F, N.le, N.runs, N.sf
G.VAR["linL"] = ([0, 1, 2, 3, 4, 5, 7], True)
fl = F.fit(runs, 1150, F.COLS["pd"])
st2 = {r["run_id"]: le.predict(N.R3, r)["frequency"] for r in runs}
fmf = G.fit(runs, 1150, *G.VAR["fullL"], fl)
ref = {r["run_id"]: 0.5 * st2[r["run_id"]] + 0.5 * G.predict(fmf, fl, r["actions"]) for r in runs}
fm = G.fit(runs, 1150, *G.VAR["linL"], fl)
pv = {r["run_id"]: G.predict(fm, fl, r["actions"]) for r in runs}
sels = {"in": lambda r: r["t"] <= 1150, "W1": lambda r: (r["t"] > 1150) & (r["t"] <= 1325), "W2": lambda r: r["t"] > 1325,
        "short": lambda r: np.full(r["T"], r["exp"] != "E103L")}
for w in (0.5, 1.0):
    line = f"linL w{w}"
    for tag, s in sels.items():
        a, b = [], []
        for r in runs:
            m = s(r) & ~np.isnan(r["y"]["frequency"])
            if not m.any():
                continue
            y = r["y"]["frequency"][m]
            a.append(1 / (1 + np.abs(ref[r["run_id"]][m] - y) / sf))
            b.append(1 / (1 + np.abs(((1 - w) * st2[r["run_id"]] + w * pv[r["run_id"]])[m] - y) / sf))
        line += f" | {tag} R5like {np.mean(np.concatenate(a)):.4f} cand {np.mean(np.concatenate(b)):.4f}"
    print(line, flush=True)
R = {"price_signal": 1.5, "reserve_dispatch": 0.0, "charging_allowance": 1.0, "interconnector": 1.0}
for c in (0.0, 0.5, 1.0):
    acts = [R] * 300 + [dict(R, charging_allowance=c)] * 300
    for name, f in (("linL", fm), ("fullL", fmf)):
        p = G.predict(f, fl, acts)
        print(f"settled r hold, charging {c}: {name} {p[-1]:.3f}")
