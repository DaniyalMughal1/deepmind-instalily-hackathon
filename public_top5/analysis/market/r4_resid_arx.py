"""R4 lane: linear residual filter bank on top of (R3 base + reset anchor tau 20.6), read-only.
D = sum_tau c_tau EMA_tau(a) + d_tau EMA_tau(b)  (a = ir/0.1, b = tax/0.05, EMAs from 0 at reset), soft-L1 fit with a
ridge penalty. Holdouts as r4_pricefit2 (+ LORO over all six runs). Variants: 'a' (interest only), 'ab' (both), 'u'
(u = a - b only)."""
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
import r4_pricefit2 as F2  # noqa: E402
import r4_ucorr as UC  # noqa: E402

TAUS = (5.0, 15.0, 40.0, 120.0, 400.0)
RUNS = H.RUNS


def ema(x, tau):
    out, m = np.empty(len(x)), 0.0
    k = 1.0 / tau
    for i, v in enumerate(x):
        m += (v - m) * k
        out[i] = m
    return out


def feats(r, var):
    a, b = F2.CT[r['run_id']]
    cols = []
    if var in ('a', 'ab'):
        cols += [ema(a, t) for t in TAUS]
    if var == 'ab':
        cols += [ema(b, t) for t in TAUS]
    if var == 'u':
        cols += [ema(a - b, t) for t in TAUS]
    return np.column_stack(cols)


X = {}
B0 = {}
for r in RUNS:
    o = H.BASE_OUT[r['run_id']]['price']
    B0[r['run_id']] = o + UC.anchor(r, o, 20.57)


def fit(var, fitm, lam=3.0):
    Xs = {r['run_id']: feats(r, var) for r in RUNS}
    ncol = next(iter(Xs.values())).shape[1]

    def res(c):
        e = np.concatenate([(B0[r['run_id']] + Xs[r['run_id']] @ c - r['y']['price'])[fitm[r['run_id']]] for r in RUNS])
        return np.concatenate([e, np.sqrt(lam) * c])
    s = least_squares(res, np.zeros(ncol), loss='soft_l1', f_scale=3.0)
    return s.x, Xs


def evaluate(c, Xs, mask):
    sc, sb, line = [], [], []
    for r in RUNS:
        mk = mask[r['run_id']]
        if not mk.any():
            continue
        y = r['y']['price'][mk]
        p = (B0[r['run_id']] + Xs[r['run_id']] @ c)[mk]; b = B0[r['run_id']][mk]
        a1 = 1 / (1 + np.abs(p - y) / 6.5); b1 = 1 / (1 + np.abs(b - y) / 6.5)
        sc.append(a1); sb.append(b1); line.append(f"{r['exp']}:{a1.mean() - b1.mean():+.3f}")
    return np.concatenate(sc).mean() - np.concatenate(sb).mean(), ' '.join(line)


def loro_masks(exp):
    fit, test = {}, {}
    for r in RUNS:
        ok = ~np.isnan(r['y']['price'])
        fit[r['run_id']] = ok & (r['exp'] != exp); test[r['run_id']] = ok & (r['exp'] == exp)
    return fit, test


if __name__ == '__main__':
    var = sys.argv[1]
    lam = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
    for h in ['none', 'W1', 'E103L800'] + ['LORO:' + e for e in ('E102A', 'E102B', 'E101A', 'E101B', 'P1')]:
        if h.startswith('LORO:'):
            fm, tm = loro_masks(h[5:])
        else:
            fm, tm = F2.masks(h)
        c, Xs = fit(var, fm, lam)
        f = evaluate(c, Xs, fm)
        msg = f"{var} lam{lam} {h:11s} fit {f[0]:+.4f}"
        if h != 'none':
            t = evaluate(c, Xs, tm)
            msg += f" | HELD {t[0]:+.4f} {t[1]}"
        else:
            msg += ' ' + f[1]
        print(msg, '| c', np.round(c, 2).tolist(), flush=True)
