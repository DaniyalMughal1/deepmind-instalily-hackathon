"""Test-like bite of the fixed-clearing-time drain rule (MULT -> 0, optional N0) and its gain IF the truth is empty
(ship ~0.3, retail 0) on the rows it changes (local evidence: every r-hold >= +66 after a load is empty)."""
import sys, json, time
sys.path.insert(0, 'public_top5/analysis/supply_chain'); sys.path.insert(0, 'build')
import numpy as np
from common import MODEL, MOD, SIG, variant
from _runner import schedule

meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
V = {}
for mult, n0 in ((0.0, 80), (0.0, 70), (0.0, 60), (1.0, 80), (0.5, 80)):
    V['MULT%.1f_N0%d' % (mult, n0)] = variant(lambda m, a=mult, b=n0: (m['structure'][0].__setitem__('MULT', a), m['structure'][0].__setitem__('N0', b)))
rng = np.random.default_rng(20260927)
acc = {k: {o: [] for o in SIG} for k in V}
frac = {k: {o: 0 for o in SIG} for k in V}
N = 0
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    b = MOD.forecast(MODEL, sch, init)
    N += 4000
    for k, m in V.items():
        v = MOD.forecast(m, sch, init)
        for o in SIG:
            ch = v[o] != b[o]
            frac[k][o] += int(ch.sum())
            truth = 0.3 if o == 'shipments' else 0.0
            if o == 'inventory_supplier':
                continue
            g = 1 / (1 + np.abs(v[o][ch] - truth) / SIG[o]) - 1 / (1 + np.abs(b[o][ch] - truth) / SIG[o])
            acc[k][o].append(g)
for k in V:
    tot = {o: (np.concatenate(acc[k][o]).sum() / N if acc[k][o] else 0.0) for o in ('shipments', 'inventory_retail')}
    print('%-16s changed rows: ship %.3f sup %.3f ret %.3f | gain if empty-truth: ship %+.4f ret %+.4f -> system %+.4f' % (
        k, frac[k]['shipments'] / N, frac[k]['inventory_supplier'] / N, frac[k]['inventory_retail'] / N, tot['shipments'], tot['inventory_retail'], (tot['shipments'] + tot['inventory_retail']) / 3))
