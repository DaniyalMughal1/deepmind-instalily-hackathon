"""R5 power_grid: deploy fit of the load-law-driven frequency law (variant fullL of r5_freq_loadlaw_fit.py: all 8 st2
phi columns + the deployed pg_load_pd load as an exogenous input; n=3, tau 300, seeds 0-4) on ALL local rows, with
the load column taken from the deployed R4 folder (= the runtime out["load"] the layer sees). Writes the layer
parameter block (pg_freq_ll) to OUT.json and prints in-sample frequency scores vs R4.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_freq_ll_deploy.py OUT.json
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r5_freq_loadlaw_fit as G  # noqa: E402

F, le, runs, sf = G.F, G.le, G.runs, G.sf
lp = {r["run_id"]: le.predict(G.R4, r)["load"] for r in runs}
fm = G.fit(runs, 10 ** 6, list(range(8)), True, None, lpaths=lp)
ex = F.export(fm)
MODEL = F.MODEL
ex.update({"kind": "pg_freq_ll", "controls": MODEL["controls"], "r": MODEL["r"], "u_lo": MODEL["u_lo"], "u_hi": MODEL["u_hi"],
           "l_mu": G.LMU, "l_sd": G.LSD, "lo": MODEL["obs"]["frequency"]["lo"], "hi": MODEL["obs"]["frequency"]["hi"]})
for m in ex["members"]:
    m.pop("loss", None)
ex.pop("cols", None)
Path(sys.argv[1]).write_text(json.dumps(ex))
for r in runs:
    y = r["y"]["frequency"]; ok = ~np.isnan(y)
    pv = G.predict(fm, None, r["actions"], lp[r["run_id"]]); pb = le.predict(G.R4, r)["frequency"]
    print(r["exp"], "in-sample freq R4 %.4f cand %.4f" % (np.mean(1 / (1 + np.abs(pb[ok] - y[ok]) / sf)), np.mean(1 / (1 + np.abs(pv[ok] - y[ok]) / sf))))
print("abs lam", [np.abs(m["lam"]).round(4).tolist() for m in fm["members"]])
