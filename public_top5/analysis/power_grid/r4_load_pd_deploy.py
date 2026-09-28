"""R4 power_grid: deploy fit of the restricted load model (price + dispatch inputs only; n=3, tau 300, seeds 0-4) on
ALL local rows (E103L + W1 + W2 + short runs), exported as the parameter block of the candidate layer
pg_load_pd (models/release/top5/cand4/power_grid/r4_load_pd). Also prints steady states of 1,000-step holds.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r4_load_pd_deploy.py OUT.json
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_load_restricted_fit as F  # noqa: E402

le = F.le
runs = le.load_runs("power_grid")
fm = F.fit(runs, 10 ** 6, F.COLS["pd"])
ex = F.export(fm)
Path(sys.argv[1]).write_text(json.dumps(ex))
sig = le.sigmas(runs)["load"]
for r in runs:
    y = r["y"]["load"]; ok = ~np.isnan(y)
    pv = F.predict(fm, r["actions"]); pb = le.predict(F.BASE, r)["load"]
    print(r["exp"], "in-sample load st2 %.4f pd %.4f" % (np.mean(1 / (1 + np.abs(pb[ok] - y[ok]) / sig)), np.mean(1 / (1 + np.abs(pv[ok] - y[ok]) / sig))))
REF = {"price_signal": 1.5, "reserve_dispatch": 0.0, "charging_allowance": 1.0, "interconnector": 1.0}
init = {"load": 103.4, "frequency": 50.03, "renewable_share": 0.30}
for kw in [{}, {"price_signal": 0.0}, {"price_signal": 0.4}, {"price_signal": 0.8}, {"price_signal": 2.0},
           {"reserve_dispatch": 75.0}, {"reserve_dispatch": 150.0}, {"price_signal": 0.0, "reserve_dispatch": 150.0}]:
    acts = [dict(REF, **kw)] * 1000
    pv = F.predict(fm, acts); pb = np.array([x["load"] for x in F.RT.predict(dict(init), acts, {})])
    print("hold", kw, "pd t500-1000 %.2f (sd %.3f) st2 %.2f" % (pv[500:].mean(), pv[500:].std(), pb[500:].mean()))
print("abs lam", [np.abs(m["lam"]).round(4).tolist() for m in fm["members"]])
