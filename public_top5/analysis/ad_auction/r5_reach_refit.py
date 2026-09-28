"""R5/R6 ad_auction: refit the reach-depletion spend law (c, g, beta, kappa, tau) with the per-audience rival win as its
driver (the chain order capkill -> ad_win_rival -> ad_auction_reach of r5_ad_rivalspend) instead of the observed win it
was originally fitted on. Fit rows: t <= 1150 (E103L late rows held out), bid > 0. Residual (pred - y) / public-like
sigma, soft_l1. Writes the fitted params to the scratchpad path given as argv[1]."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402

F = 'models/release/top5/cand5/ad_auction/r5_ad_rivalspend'
mod = le.load(F)
M0 = json.loads(Path(F, 'model.json').read_text())
KINDS = [s['kind'] for s in M0['structure']]
IR = KINDS.index('ad_auction_reach')
runs = le.load_runs('ad_auction')
sig = le.sigmas(runs)
SS = sig['spend'] * 0.2844
PN = ('c', 'g', 'beta', 'kappa', 'tau')
PRE = []
for r in runs:
    M = copy.deepcopy(M0)
    M['structure'] = M0['structure'][:IR]
    PRE.append(mod.forecast(M, r['actions'], dict(r['initial'])))
REACH = mod._LAYERS['ad_auction_reach']


def spend_of(p, i, r):
    st = copy.deepcopy(M0['structure'][IR])
    st['par'] = dict(zip(PN, map(float, p)))
    return REACH(st, r['actions'], r['initial'], dict(PRE[i]))['spend']


def resid(p, sel):
    out = []
    for i, r in enumerate(runs):
        y = r['y']['spend']
        b = np.array([a['bid'] for a in r['actions']])
        m = sel(r) & (b > 0) & ~np.isnan(y)
        out.append((spend_of(p, i, r)[m] - y[m]) / SS)
    return np.concatenate(out)


if __name__ == '__main__':
    early = lambda r: (r['t'] <= 1150) if r['exp'] == 'E103L' else np.ones(r['T'], bool)  # noqa: E731
    p0 = [float(M0['structure'][IR]['par'][k]) for k in PN]
    sol = least_squares(lambda p: resid(p, early), p0, bounds=([1, 0.3, 0.1, 0, 2], [5000, 3, 10, 5, 500]),
                        loss='soft_l1', f_scale=1.0, x_scale=[20, 0.05, 0.05, 0.02, 5])
    Path(sys.argv[1]).write_text(json.dumps(dict(zip(PN, map(float, sol.x)))))
    sys.stdout.write('p0 ' + str(np.round(p0, 4).tolist()) + '\nfit ' + str(np.round(sol.x, 4).tolist()) + '\n')
