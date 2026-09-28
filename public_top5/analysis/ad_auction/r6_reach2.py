"""Alternative reach laws: depletion driver weff * pr^q (q free), refit; spend-only scores (public-like sigma)."""
import copy, json, sys, math
from pathlib import Path
sys.path.insert(0, '/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ad')
import numpy as np
from scipy.optimize import least_squares
import ev
le = ev.le
F = str(ev.ROOT / 'models/release/top5/R5/ad_auction')
mod = le.load(F)
M0 = json.loads(Path(F, 'model.json').read_text())
KINDS = [s['kind'] for s in M0['structure']]
IR = KINDS.index('ad_auction_reach')
ST = M0['structure'][IR]
runs = ev.runs
SS = ev.PS['spend']
EDGES = np.asarray(ST['edges'])
LO, WID = EDGES[:-1], EDGES[1:] - EDGES[:-1]
DATA = []
for r in runs:
    M = copy.deepcopy(M0); M['structure'] = M0['structure'][:IR]
    pre = mod.forecast(M, r['actions'], dict(r['initial']))
    bid = np.array([a['bid'] for a in r['actions']]); cap = np.array([a['budget_cap'] for a in r['actions']])
    br = np.array([a['targeting_breadth'] for a in r['actions']])
    y = r['y']['spend']
    ok = (bid > 0) & ~np.isnan(y)
    late = r['t'] > 1150
    DATA.append(dict(win=np.clip(np.nan_to_num(pre['win_rate']), 0, 1), bid=bid, cap=cap, br=br, y=y, e=ok & ~late, l=ok & late, exp=r['exp']))


def path(p, d, q):
    c, g, beta, kappa, tau = p[:5]
    e = EDGES ** g
    m = c * (e[1:] - e[:-1])
    A = np.ones(len(m)); rec = 1 / tau
    n = len(d['win']); out = np.zeros(n)
    for t in range(n):
        cov = np.clip((d['br'][t] - LO) / WID, 0, 1)
        opp = float(np.dot(m * cov, A))
        b = d['bid'][t]
        pr = 1 - math.exp(-b / beta) if b > 0 else 0.0
        w = d['win'][t]
        po = pr * opp
        s = min(max(d['cap'][t], 0), w * po)
        out[t] = s
        weff = s / po if po > 1e-12 else 0.0
        drv = weff * (pr ** q)
        A = np.clip(A * (1 - min(kappa * drv, 1) * cov) + (1 - A) * rec, 0, 1)
    return out


def resid(p, q):
    return np.concatenate([(path(p, d, q)[d['e']] - d['y'][d['e']]) / SS for d in DATA])


def score(p, q):
    se, sl = [], []
    for d in DATA:
        s = 1 / (1 + np.abs(path(p, d, q) - d['y']) / SS)
        se.append(s[d['e']]); sl.append(s[d['l']])
    return round(float(np.mean(np.concatenate(se))), 4), round(float(np.mean(np.concatenate(sl))), 4)


if __name__ == '__main__':
    p0 = [float(ST['par'][k]) for k in ('c', 'g', 'beta', 'kappa', 'tau')]
    print('base q0', score(p0, 0.0))
    res = {}
    for q in [float(x) for x in sys.argv[1:]]:
        best = None
        for tau0, k0 in ((69.6, 0.118), (30, 0.3), (15, 0.6)):
            x0 = [p0[0], p0[1], p0[2], k0, tau0]
            sol = least_squares(lambda p: resid(p, q), x0, bounds=([1, 0.3, 0.1, 0, 2], [5000, 3, 10, 5, 500]), loss='soft_l1',
                                f_scale=1.0, x_scale=[50, 0.1, 0.1, 0.05, 5], max_nfev=200)
            if best is None or sol.cost < best.cost:
                best = sol
        print('q', q, np.round(best.x, 4).tolist(), 'cost', round(best.cost, 2), 'score e/l', score(best.x, q), flush=True)
        res[q] = best.x.tolist()
    Path('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ad/reach2_res.json').write_text(json.dumps(res))
