"""Test-like schedules: r-hold rows by steps since the last load; how often R2 still predicts retail/shipments > 0 there."""
import sys, json
sys.path.insert(0, 'public_top5/tools'); sys.path.insert(0, 'build')
import numpy as np
import localeval as le
from _runner import schedule

meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
rng = np.random.default_rng(5)
mod = le.load('models/release/top5/R2/supply_chain')
bins = [(0, 30), (30, 60), (60, 80), (80, 120), (120, 200), (200, 400), (400, 4000)]
acc = {b: {'n': 0, 'ret>0': 0, 'ship>0': 0, 'ret': [], 'ship': []} for b in bins}
N = 0
nep = 40
for ep in range(nep):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    rows = mod.predict(dict(init), list(sch), {})
    sl = 10 ** 6
    for t, (a, row) in enumerate(zip(sch, rows)):
        N += 1
        if a['order_quantity'] > 0:
            sl = 0
            continue
        sl += 1
        if a['receiving_effort'] < 1.0:
            continue
        for b in bins:
            if b[0] < sl <= b[1]:
                d = acc[b]; d['n'] += 1
                d['ret>0'] += row['inventory_retail'] > 0; d['ship>0'] += row['shipments'] > 0
                d['ret'].append(row['inventory_retail']); d['ship'].append(row['shipments'])
print('total rows', N)
for b in bins:
    d = acc[b]
    if d['n']:
        print('since load %4d-%4d: %.3f of all rows | ret>0 %.2f mean ret %.1f | ship>0 %.2f mean ship %.2f' % (b[0], b[1], d['n'] / N, d['ret>0'] / d['n'], np.mean(d['ret']), d['ship>0'] / d['n'], np.mean(d['ship'])))
