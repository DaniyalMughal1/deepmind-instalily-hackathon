"""Does the chain win_rate carry a spurious budget_cap dependence? Compare win from forecasts with budget_cap
replaced by a constant (20 / 50 / 100) vs the base, on all runs (score gain per run)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le
F = 'models/release/best_public/ad_auction'
runs = le.load_runs('ad_auction')
sig = le.sigmas(runs)
mod = le.load(F)
M = dict(mod._MODEL) if getattr(mod, '_MODEL', None) else None
import json
from pathlib import Path
M = json.loads(Path(F, 'model.json').read_text())
for capc in (20.0, 40.0, 60.0, 100.0):
    line = f"cap:={capc:5.1f} "
    allb, alln = [], []
    for r in runs:
        base = le.predict(F, r)['win_rate']
        acts = [dict(a, budget_cap=capc) for a in r['actions']]
        alt = mod.forecast(M, acts, dict(r['initial']))['win_rate']
        # keep kill + binding behaviour from base: only use alt where base spend < cap (non-binding) and bid>0
        y = r['y']['win_rate']
        sb = 1 / (1 + np.abs(base - y) / sig['win_rate'])
        sn = 1 / (1 + np.abs(alt - y) / sig['win_rate'])
        ok = ~np.isnan(sb)
        line += f"{r['exp']}:{np.mean(sn[ok])-np.mean(sb[ok]):+.4f} "
        allb.append(sb[ok]); alln.append(sn[ok])
    line += f"pooled {np.mean(np.concatenate(alln))-np.mean(np.concatenate(allb)):+.4f}"
    print(line)
