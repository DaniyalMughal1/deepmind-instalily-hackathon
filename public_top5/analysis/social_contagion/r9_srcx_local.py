"""R9 local support for source-split extensions on R8 (all deltas vs R8, x1e4, at local sigma and 0.22 x local).
Masks: train = E103L t<=1150, late = W1 continuation t>1150 (out-of-time), e101/p1 = out-of-run with incentive,
noinc = E102A/B + W2 (out-of-run, no incentive), other = all non-E103L, all = every row.
Fits use the r8_srcconv_fit convention (sqrt-|e| residuals, log-parameters) on train only and on all rows.
Usage: r9_srcx_local.py"""
import math
import sys

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_sim as S  # noqa: E402

B1, BP = S.scores(S.TH0), S.scores(S.TH0, 0.22)


def rep(tag, th):
    s1, sp = S.scores(th), S.scores(th, 0.22)
    print(f'{tag:34s} loc', {k: round(1e4 * (s1[k] - B1[k])) for k in s1},
          'pub', {k: round(1e4 * (sp[k] - BP[k])) for k in sp}, flush=True)


def fit(free, keys, x0, lo, hi, base=None):
    base = base or S.TH0
    sel = []
    for r, U, Y, y0 in S.DATA:
        m = np.zeros(r['T'], bool)
        for key in keys:
            m |= S.masks(r)[key]
        m &= ~np.isnan(Y[:, 0])
        if m.any():
            last = int(np.nonzero(m)[0].max()) + 1
            sel.append((U[:last], Y[:last], y0, m[:last]))

    def resid(x):
        th = dict(base)
        th.update({k: math.exp(v) for k, v in zip(free, x)})
        e = np.concatenate([((S.pred(th, U, y0) - Y) / S.SIG[None, :])[m].ravel() for U, Y, y0, m in sel])
        return np.sign(e) * np.sqrt(np.abs(e) + 1e-4)
    sol = least_squares(resid, np.log(x0), bounds=(np.log(lo), np.log(hi)), max_nfev=200)
    th = dict(base)
    th.update({k: math.exp(v) for k, v in zip(free, sol.x)})
    return th


if __name__ == '__main__':
    T = S.TH0
    print('R8 base loc', {k: round(v, 4) for k, v in B1.items()})
    print('R8 base pub', {k: round(v, 4) for k, v in BP.items()})
    for free, x0, lo, hi in ((['k1c'], [0.33], [1e-4], [2.0]),
                             (['kEc'], [T['kE'] * 1.1], [1e-4], [3.0]),
                             (['k0c'], [T['k0'] * 0.95], [0.05], [1.5]),
                             (['k1c', 'kEc'], [0.33, T['kE']], [1e-4, 1e-4], [2.0, 3.0]),
                             (['dca', 'dcb'], [T['da'] * 1.2, T['db'] * 1.2], [1e-4, 1e-4], [0.5, 0.5])):
        for keys in (['train'], ['all']):
            th = fit(free, keys, x0, lo, hi)
            rep(f"fit {'+'.join(free)} on {keys[0]} " + ' '.join(f'{k}={th[k]:.4f}' for k in free), th)
    for kEc in (0.36, 0.38, 0.40, 0.42):
        rep(f'grid kEc={kEc}', dict(T, kEc=kEc))
    for k0c in (0.72, 0.70, 0.68):
        rep(f'grid k0c={k0c}', dict(T, k0c=k0c))
    for m in (1.2, 1.5, 2.0):
        rep(f'grid dc=x{m}', dict(T, dca=T['da'] * m, dcb=T['db'] * m))
