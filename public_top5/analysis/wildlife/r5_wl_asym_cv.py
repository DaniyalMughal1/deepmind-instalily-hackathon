"""R5 wildlife: asymmetric corridor filter for the predator law (open = fast emigration, close = slow re-settlement).
z_t = z_{t-1} + (c_t - z_{t-1}) / (tau_up if c_t > z_{t-1} else tau_dn); law = a + b_f z + b_s EMA_slow(c) + g D(prey).
Coefficients by lstsq on observed prey (E103L t=150..1350 + P1 t=150..350, as R3); block-CV (6 blocks, leave-one-out)
scored on the R4 base's own prey forecast; late test = fit on t<=1150, score t=1151..1350. Sigma x1.0 and x0.18."""
import sys, json, itertools
sys.path.insert(0, 'public_top5/tools')
import numpy as np, localeval as le
from scipy.signal import lfilter
runs = le.load_runs('wildlife'); SIG = le.sigmas(runs)
R = {r['exp']: r for r in runs}
BASE = 'models/release/top5/R4/wildlife'
PB = {e: le.predict(BASE, r) for e, r in R.items()}
PAIR = {'predator_north': 'prey_north', 'predator_south': 'prey_south'}
def ema(x, tau):
    a = np.exp(-1.0 / tau); return lfilter([1 - a], [1, -a], np.asarray(x, float), zi=[0.0])[0]
def asym(c, tu, td):
    z = np.empty(len(c)); p = 0.0
    for i, v in enumerate(c):
        p = p + (v - p) / (tu if v > p else td); z[i] = p
    return z
def ctrl(r, k): return np.array([a[k] for a in r['actions']], float)
def F(r, prey, spec):
    tu, td, ts, s1, s2 = spec
    c = ctrl(r, 'corridor_access')
    s = np.clip((100.0 - np.maximum(prey, 0)) / 100.0, 0, None)
    zf = asym(c, tu, td) if td != tu else ema(c, tu)
    return np.column_stack([zf, ema(c, ts), ema(ema(s, s1), s2), np.ones(len(c))])
BLOCKS = [('P1', 150, 350), ('E103L', 150, 420), ('E103L', 421, 600), ('E103L', 601, 876), ('E103L', 877, 1150), ('E103L', 1151, 1350)]
def fit(spec, o, blocks):
    X = []; Y = []
    for e, lo, hi in blocks:
        r = R[e]; m = (r['t'] >= lo) & (r['t'] <= hi)
        X.append(F(r, r['y'][PAIR[o]], spec)[m]); Y.append(r['y'][o][m])
    cf, *_ = np.linalg.lstsq(np.vstack(X), np.concatenate(Y), rcond=None)
    return cf
def score(spec, o, cf, blk, ks):
    e, lo, hi = blk; r = R[e]; m = (r['t'] >= lo) & (r['t'] <= hi)
    pr = np.clip(F(r, PB[e][PAIR[o]], spec) @ cf, 1.3, 2.6)
    return np.mean(1 / (1 + np.abs(pr[m] - r['y'][o][m]) / (ks * SIG[o]))), m.sum()
def evaluate(spec):
    out = {}
    for ks in (1.0, 0.18):
        cv = []; late = []
        for o in PAIR:
            for bi, b in enumerate(BLOCKS):
                cf = fit(spec, o, [x for j, x in enumerate(BLOCKS) if j != bi])
                s, n = score(spec, o, cf, b, ks); cv.append((s, n))
            cf = fit(spec, o, BLOCKS[:5])
            late.append(score(spec, o, cf, BLOCKS[5], ks)[0])
        out[ks] = (sum(s * n for s, n in cv) / sum(n for _, n in cv), np.mean(late))
    return out
if __name__ == '__main__':
    ref = (6.0, 6.0, 40.0, 10.0, 40.0)
    r0 = evaluate(ref)
    sys.stdout.write('ref %s cv1 %.4f late1 %.4f | cv.18 %.4f late.18 %.4f\n' % (ref, r0[1.0][0], r0[1.0][1], r0[0.18][0], r0[0.18][1]))
    res = []
    grid = list(itertools.product((2.0, 3.0, 4.0, 6.0), (6.0, 8.0, 10.0, 13.0, 16.0, 20.0), (40.0,), (10.0,), (40.0,)))
    for spec in grid:
        if spec[1] < spec[0]: continue
        v = evaluate(spec); res.append((spec, v))
        sys.stdout.write('%s cv1 %+.4f late1 %+.4f | cv.18 %+.4f late.18 %+.4f\n' % (spec, v[1.0][0] - r0[1.0][0], v[1.0][1] - r0[1.0][1], v[0.18][0] - r0[0.18][0], v[0.18][1] - r0[0.18][1]))
