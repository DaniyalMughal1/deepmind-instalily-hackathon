"""R9: search for a campaign-axis direction that improves EVERY local subset at once (train, W1 late, e101, P1, noinc)
at 0.22 x local sigma: maximize min_subset delta (vs R8), over (k1c, k1w=k1, kEc, k0c, kc/tauC).
Usage: r9_maxmin.py"""
import sys

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_sim as S  # noqa: E402

T = S.TH0
BP = S.scores(T, 0.22)
KEYS = ('train', 'late', 'e101', 'p1', 'noinc')


def th_of(x, free):
    th = dict(T)
    for k, v in zip(free, x):
        th[k] = float(v)
    return th


def obj(x, free):
    th = th_of(x, free)
    if any(th[k] < 0 for k in free):
        return 1.0
    sp = S.scores(th, 0.22)
    d = np.array([sp[k] - BP[k] for k in KEYS])
    return -(d.min() + 0.1 * d.mean())


for free, x0 in ((['k1c', 'k1'], [0.33, 0.41]), (['k1c', 'kEc'], [0.34, 0.345]), (['k1c', 'k0c'], [0.33, 0.74]),
                 (['k1c', 'k1', 'kEc', 'k0c'], [0.33, 0.41, 0.345, 0.74]), (['k1c', 'kc', 'tauC'], [0.33, 0.003, 8.9])):
    r = minimize(obj, x0, args=(free,), method='Nelder-Mead', options={'maxiter': 250, 'xatol': 1e-4, 'fatol': 1e-6})
    th = th_of(r.x, free)
    sp, s1 = S.scores(th, 0.22), S.scores(th)
    print(' '.join(f'{k}={th[k]:.4f}' for k in free), 'pub', {k: round(1e4 * (sp[k] - BP[k])) for k in sp},
          'min', round(-1e4 * r.fun), flush=True)
