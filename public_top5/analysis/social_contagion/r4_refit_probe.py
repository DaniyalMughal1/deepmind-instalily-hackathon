"""R4 probe: conditional 1-3 parameter refits of the st3 compartment model (other params frozen); fit on runs (t<=1150,
no W2), score out-of-sample W1 (t>1150) and W2 fresh reset at public-like sigma (k x local, k~0.22 from the st3 public
match) and at local sigma."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import DATA, TH0, OBS, sig, pred, masks

K = 0.22


def scores(th, k=K):
    s = np.array([sig[o] for o in OBS]) * k
    acc = {}
    for r, U, Y, y0 in DATA:
        P = pred(th, r, U, y0)
        S = 1 / (1 + np.abs(P - Y) / s[None, :])
        for key, m in masks(r).items():
            ok = m & ~np.isnan(S[:, 0])
            acc.setdefault(key, []).append(S[ok])
        acc.setdefault(r['exp'], []).append(S[~np.isnan(S[:, 0])])
    return {key: float(np.mean(np.vstack(v))) for key, v in acc.items() if sum(len(x) for x in v)}


PROBES = {
    'expect': (['tauE', 'kE'], [TH0['tauE'], TH0['kE']], [1.0, 1e-4], [2000.0, 2.0]),
    'disap': (['tauR', 'dH'], [TH0['tauR'], TH0['dH']], [2.0, 1e-3], [2000.0, 1.0]),
    'size': (['Na', 'Nb'], [TH0['Na'], TH0['Nb']], [120.0, 80.0], [3000.0, 3000.0]),
    'churn': (['da', 'db'], [TH0['da'], TH0['db']], [1e-3, 1e-3], [0.3, 0.3]),
    'word': (['wa', 'wb'], [TH0['wa'], TH0['wb']], [1e-4, 1e-4], [0.5, 0.5]),
    'conv': (['k0', 'k1'], [TH0['k0'], TH0['k1']], [0.05, 1e-4], [1.0, 0.5]),
    'onboard': (['W'], [TH0['W']], [3.0], [30.0]),
}
if __name__ == '__main__':
    which = sys.argv[1:] or list(PROBES)
    base = scores(TH0)
    print('base', {k: round(v, 4) for k, v in base.items()})
    for name in which:
        free, x0, lo, hi = PROBES[name]
        for keys in (['runs'], ['runs', 'w1', 'w2']):
            th, cost = T0.fit(free, keys, x0=x0, lo=lo, hi=hi)
            sc = scores(th)
            print(f"{name:8s} fit {'+'.join(keys):12s}", {k: round(th[k], 5) for k in free},
                  {k: round(sc[k] - base[k], 4) for k in ('runs', 'w1', 'w1pre', 'w1tail', 'w2')})
