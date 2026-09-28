"""R4 win-map probe: static auction win map m(bid, br) = wmax (1 - exp(-(bid/s)^k)) exp(-gam (br - 0.55)), replacing the
L1 chain win BEFORE the pacing throttle (win = m f^0.6; spend untouched). Fit on non-binding rows (f >= 0.999, bid > 0);
scores win_rate at public-like sigma (0.2844 x local) on all rows, late rows (t > 1150) and leave-one-run-out."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402

F = 'models/release/top5/R3/ad_auction'
M0 = json.loads(Path(F, 'model.json').read_text())
mod = le.load(F)
runs = le.load_runs('ad_auction')
sig = le.sigmas(runs)
SW = sig['win_rate'] * 0.2844


def fc(r, g):
    M = copy.deepcopy(M0)
    M['structure'][2]['gamma'] = g
    return mod.forecast(M, r['actions'], dict(r['initial']))


D = []
for r in runs:
    w0 = fc(r, 0.0)['win_rate']
    w1 = fc(r, 1.0)['win_rate']
    f = np.where(w0 > 1e-9, w1 / np.maximum(w0, 1e-9), 1.0)
    b = np.array([a['bid'] for a in r['actions']])
    br = np.array([a['targeting_breadth'] for a in r['actions']])
    D.append((r, w0, np.clip(f, 0, 1), b, br))


def wmap(p, b, br):
    wmax, s, k, gam = p
    return np.where(b > 0, wmax * (1 - np.exp(-(np.maximum(b, 0) / s) ** k)) * np.exp(-gam * (br - 0.55)), 0.0)


def resid(p, sel):
    out = []
    for r, w0, f, b, br in D:
        y = r['y']['win_rate']
        m = sel(r) & (f >= 0.999) & (b > 0) & ~np.isnan(y)
        out.append((wmap(p, b[m], br[m]) - y[m]) / SW)
    return np.concatenate(out)


def score(p, g=0.6, lam=1.0):
    res = {}
    for r, w0, f, b, br in D:
        y = r['y']['win_rate']; ok = ~np.isnan(y)
        base = w0 * f ** g
        new = (lam * wmap(p, b, br) + (1 - lam) * w0) * f ** g
        sb = 1 / (1 + np.abs(base - y)[ok] / SW)
        sn = 1 / (1 + np.abs(new - y)[ok] / SW)
        res[r['exp']] = (sb.mean(), sn.mean())
        if r['exp'] == 'E103L':
            L = r['t'][ok] > 1150
            res['late'] = (sb[L].mean(), sn[L].mean())
    return res


def fit(sel):
    sol = least_squares(lambda p: resid(p, sel), [0.735, 3.3, 1.2, 0.47], bounds=([0.2, 0.3, 0.3, -3], [1.0, 20, 5, 5]),
                        loss='soft_l1', f_scale=1.0)
    return sol.x


if __name__ == '__main__':
    allsel = lambda r: np.ones(r['T'], bool)
    early = lambda r: (r['t'] <= 1150) if r['exp'] == 'E103L' else np.ones(r['T'], bool)
    p_all = fit(allsel)
    p_early = fit(early)
    print('p_all', np.round(p_all, 4).tolist(), 'p_early', np.round(p_early, 4).tolist())
    for tag, p in (('all-fit', p_all), ('early-fit', p_early)):
        for lam in (1.0, 0.5):
            res = score(p, lam=lam)
            print(tag, 'lam', lam, {k: f"{v[0]:.4f}->{v[1]:.4f} ({v[1]-v[0]:+.4f})" for k, v in res.items()})
    for ex in ('E102S', 'E101A', 'E101B', 'P1'):
        p = fit(lambda r, ex=ex: early(r) & (r['exp'] != ex))
        res = score(p)
        print('LORO', ex, f"{res[ex][0]:.4f}->{res[ex][1]:.4f} ({res[ex][1]-res[ex][0]:+.4f})", np.round(p, 3).tolist())
    tot = [[], []]
    for r, w0, f, b, br in D:
        pass
    np.save('/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/winmap_all.npy', p_all)
