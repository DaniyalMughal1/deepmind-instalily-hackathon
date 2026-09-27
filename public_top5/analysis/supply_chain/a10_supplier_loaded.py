"""Supplier under load (order > 0): gated scale / shift per run, late rows, receiving bins (read-only)."""
import sys
sys.path.insert(0, 'public_top5/analysis/supply_chain')
import numpy as np
from common import MODEL, RUNS, SIG, preds

S = SIG['inventory_supplier']
rows = []
for r in RUNS:
    p = preds(MODEL, r)['inventory_supplier']
    y = r['y']['inventory_supplier']
    oq = np.array([a['order_quantity'] for a in r['actions']])
    rc = np.array([a['receiving_effort'] for a in r['actions']])
    pr = np.array([a['production_effort'] for a in r['actions']])
    ok = np.isfinite(y)
    rows.append(dict(exp=r['exp'], t=r['t'][ok], p=p[ok], y=y[ok], oq=oq[ok], rc=rc[ok], pr=pr[ok]))
G = [1.0, 0.97, 0.95, 0.9, 0.85, 0.8, 0.7]


def rep(fn, lab):
    vals = []
    for g in G:
        P, Y = [], []
        for d in rows:
            m = fn(d)
            P.append(g * d['p'][m]); Y.append(d['y'][m])
        P, Y = np.concatenate(P), np.concatenate(Y)
        vals.append(np.mean(1 / (1 + np.abs(P - Y) / S)))
    n = sum(int(fn(d).sum()) for d in rows)
    print('%-30s n=%4d base %.4f | ' % (lab, n, vals[0]) + ' '.join('%+.4f' % (v - vals[0]) for v in vals))


print('scale', G)
rep(lambda d: d['oq'] > 0, 'order>0 all')
rep(lambda d: (d['oq'] > 0) & (d['t'] > 1150), 'order>0 late')
for e in ['E101A', 'E101B', 'E102A', 'E102B', 'P1', 'E103L']:
    rep(lambda d, e=e: (d['oq'] > 0) & (d['exp'] == e), 'order>0 ' + e)
rep(lambda d: (d['oq'] > 0) & (d['rc'] < 0.7), 'order>0 recv<0.7')
rep(lambda d: (d['oq'] > 0) & (d['rc'] >= 0.7) & (d['rc'] < 1.2), 'order>0 recv 0.7-1.2')
rep(lambda d: (d['oq'] > 0) & (d['rc'] >= 1.2), 'order>0 recv>=1.2')
