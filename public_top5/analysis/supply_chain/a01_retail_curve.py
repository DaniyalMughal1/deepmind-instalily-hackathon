"""Retail scale curve on st2 retail (base R2 = st2 + retail x0.70). Per run, late rows, regimes (read-only)."""
import sys
sys.path.insert(0, 'public_top5/tools')
import localeval as le
import numpy as np

runs = le.load_runs('supply_chain')
sig = le.sigmas(runs)
S = sig['inventory_retail']
ST2 = 'models/release/st2/supply_chain'
A = [1.0, 0.85, 0.7, 0.6, 0.55, 0.5, 0.45, 0.4, 0.3, 0.2, 0.0]
rows = []
for r in runs:
    p = le.predict(ST2, r)['inventory_retail']
    y = r['y']['inventory_retail']
    oq = np.array([x['order_quantity'] for x in r['actions']])
    ok = np.isfinite(y)
    rows.append(dict(exp=r['exp'], t=r['t'][ok], p=p[ok], y=y[ok], oq=oq[ok]))


def sc(p, y):
    return float(np.mean(1 / (1 + np.abs(p - y) / S))) if len(y) else np.nan


def curve(sel_fn, label):
    out = []
    for a in A:
        P, Y = [], []
        for d in rows:
            m = sel_fn(d)
            P.append(a * d['p'][m]); Y.append(d['y'][m])
        P, Y = np.concatenate(P), np.concatenate(Y)
        out.append(sc(P, Y))
    base = out[A.index(0.7)]
    n = sum(int(sel_fn(d).sum()) for d in rows)
    print('%-34s n=%5d ' % (label, n) + ' '.join('%+.4f' % (v - base) for v in out), ' base0.7=%.4f' % base)


print('a:' + ' ' * 41 + ' '.join('%7.2f' % a for a in A))
curve(lambda d: np.ones(len(d['y']), bool), 'all')
curve(lambda d: d['t'] > 1150, 'late t>1150')
curve(lambda d: d['t'] > 1000, 't>1000')
curve(lambda d: (d['t'] > 300), 't>300')
for e in ['E101A', 'E101B', 'E102A', 'E102B', 'P1', 'E103L']:
    curve(lambda d, e=e: (np.ones(len(d['y']), bool) if d['exp'] == e else np.zeros(len(d['y']), bool)), 'run ' + e)
for lo, hi in [(0, 300), (300, 600), (600, 900), (900, 1150), (1150, 1315), (1315, 1500)]:
    curve(lambda d, lo=lo, hi=hi: (d['exp'] == 'E103L') & (d['t'] > lo) & (d['t'] <= hi), 'E103L t%d-%d' % (lo, hi))
curve(lambda d: d['oq'] > 0, 'order>0')
curve(lambda d: d['oq'] == 0, 'order==0')
curve(lambda d: (d['oq'] > 0) & (d['t'] > 1150), 'order>0 late')
curve(lambda d: (d['oq'] == 0) & (d['t'] > 1150), 'order==0 late')
curve(lambda d: d['y'] < 50, 'truth<50 (oracle)')
