"""Scale and shift curves for shipments / inventory_supplier on the R2 base, by run and regime (read-only)."""
import sys
sys.path.insert(0, 'public_top5/tools')
import localeval as le
import numpy as np

runs = le.load_runs('supply_chain')
sig = le.sigmas(runs)
BASE = 'models/release/top5/R2/supply_chain'
ST2R = 'models/release/st2/supply_chain'
root_pred = {}
data = []
import json
from pathlib import Path
mod = le.load(BASE)
model = json.loads(Path(BASE, 'model.json').read_text())
for r in runs:
    p = le.predict(BASE, r)
    root = mod.forecast(dict(model, structure=None), r['actions'], r['initial'])
    oq = np.array([x['order_quantity'] for x in r['actions']])
    ok = np.isfinite(r['y']['shipments'])
    data.append(dict(exp=r['exp'], t=r['t'][ok], oq=oq[ok], p={o: p[o][ok] for o in p}, y={o: r['y'][o][ok] for o in p},
                     root={o: np.asarray(root[o])[ok] for o in p}))


def curve(o, kind, grid, sel_fn, label):
    s = sig[o]
    vals = []
    for g in grid:
        P, Y = [], []
        for d in data:
            m = sel_fn(d)
            pp = d['p'][o][m]
            if kind == 'scale':
                q = g * pp
            else:
                q = np.maximum(pp + g, 0)
            if kind == 'scale_root':
                changed = d['p'][o][m] != d['root'][o][m]
                q = np.where(changed, pp, g * pp)
            P.append(q); Y.append(d['y'][o][m])
        P, Y = np.concatenate(P), np.concatenate(Y)
        vals.append(float(np.mean(1 / (1 + np.abs(P - Y) / s))))
    i0 = [i for i, g in enumerate(grid) if g == (0.0 if kind == 'shift' else 1.0)][0]
    n = sum(int(sel_fn(d).sum()) for d in data)
    print('%-9s %-24s n=%5d ' % (kind, label, n) + ' '.join('%+.4f' % (v - vals[i0]) for v in vals), ' base=%.4f' % vals[i0])


SEL = [('all', lambda d: np.ones(len(d['t']), bool)), ('late', lambda d: d['t'] > 1150), ('t>1000', lambda d: d['t'] > 1000)]
SEL += [('run ' + e, (lambda d, e=e: np.full(len(d['t']), d['exp'] == e))) for e in ['E101A', 'E101B', 'E102A', 'E102B', 'P1', 'E103L']]
SEL += [('E103L t%d-%d' % (lo, hi), (lambda d, lo=lo, hi=hi: (d['exp'] == 'E103L') & (d['t'] > lo) & (d['t'] <= hi)))
        for lo, hi in [(0, 300), (300, 600), (600, 900), (900, 1150), (1150, 1315), (1315, 1500)]]
SEL += [('order>0', lambda d: d['oq'] > 0), ('order==0', lambda d: d['oq'] == 0)]
for o, sg, hg in [('shipments', [0.8, 0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.15], [-4, -3, -2, -1, 0, 1, 2, 3, 4]),
                  ('inventory_supplier', [0.9, 0.95, 0.97, 1.0, 1.03, 1.05], [-20, -10, -5, -2, 0, 2, 5, 10])]:
    print('==', o, 'scale grid', sg, 'shift grid', hg)
    for lab, fn in SEL:
        curve(o, 'scale', sg, fn, lab)
    for lab, fn in SEL:
        curve(o, 'shift', hg, fn, lab)
