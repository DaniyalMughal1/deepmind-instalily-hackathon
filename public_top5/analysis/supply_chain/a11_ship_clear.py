"""Prototype sc_clear_fixed (in memory): local deltas vs R2 and test-like bite for N_ship, on top of MULT 0 (N0 80)."""
import sys, json, math
sys.path.insert(0, 'public_top5/analysis/supply_chain'); sys.path.insert(0, 'build')
import numpy as np
from common import MODEL, MOD, SIG, variant, summary
from _runner import schedule

ns = {'np': np, 'math': math, '_LAYERS': MOD._LAYERS}
exec(open('public_top5/analysis/supply_chain/sc_clear_layer.py').read(), ns)
late = lambda r: r['t'] > 1150


def mk(n_ship, mult0=True):
    def ed(m):
        if mult0:
            m['structure'][0]['MULT'] = 0.0
        if n_ship:
            m['structure'].insert(1, {'kind': 'sc_clear_fixed', 'N_ship': n_ship, 'RECV_MIN': 1.0})
    return variant(ed)


V = {'MULT0': mk(None)}
for k in (56, 58, 60, 62, 64, 66, 70):
    V['MULT0+ship%d' % k] = mk(k)
V['ship62 only'] = mk(62, mult0=False)
for k, m in V.items():
    summary(m, MODEL, k + ' all')
    summary(m, MODEL, k + ' late', late)
meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
rng = np.random.default_rng(20260927)
N = 0
g = {k: {'shipments': 0.0, 'inventory_retail': 0.0} for k in V}
ch = {k: {'shipments': 0, 'inventory_retail': 0, 'inventory_supplier': 0} for k in V}
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    b = MOD.forecast(MODEL, sch, init)
    N += 4000
    for k, m in V.items():
        v = MOD.forecast(m, sch, init)
        for o in ch[k]:
            c = v[o] != b[o]
            ch[k][o] += int(c.sum())
            if o in g[k]:
                tr = 0.3 if o == 'shipments' else 0.0
                g[k][o] += float(np.sum(1 / (1 + np.abs(v[o][c] - tr) / SIG[o]) - 1 / (1 + np.abs(b[o][c] - tr) / SIG[o])))
print('test-like (40 x 4000): changed fraction and gain IF truth empty on changed rows')
for k in V:
    print('%-16s ship %.3f ret %.3f sup %.3f | ship %+.4f ret %+.4f -> sys %+.4f' % (k, ch[k]['shipments'] / N, ch[k]['inventory_retail'] / N, ch[k]['inventory_supplier'] / N,
          g[k]['shipments'] / N, g[k]['inventory_retail'] / N, (g[k]['shipments'] + g[k]['inventory_retail']) / N / 3))
