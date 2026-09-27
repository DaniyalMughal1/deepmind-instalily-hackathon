"""Base (R2) predictions on test-like 4,000-step schedules: level distribution by hold kind and horizon (read-only)."""
import sys, json, time
sys.path.insert(0, 'public_top5/tools'); sys.path.insert(0, 'build')
import numpy as np
import localeval as le
from _runner import schedule

meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
rng = np.random.default_rng(7)
mod = le.load('models/release/top5/R2/supply_chain')
r, p = meta['r'], meta['p']
C = meta['controls']
acc = {}
t0 = time.time()
for ep in range(20):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    rows = mod.predict(dict(init), list(sch), {})
    for t, (a, row) in enumerate(zip(sch, rows)):
        if all(a[c] == r[c] for c in C):
            kind = 'r'
        elif a['order_quantity'] >= r['order_quantity'] + 0.7 * (p['order_quantity'] - r['order_quantity']) - 1e-9 and a['receiving_effort'] <= r['receiving_effort'] + 0.7 * (p['receiving_effort'] - r['receiving_effort']) + 1e-9 and abs(a['product_mix'] - 0.5) >= 0.2:
            kind = 'pulse'
        else:
            kind = 'uniform'
        h = 'late' if t >= 1000 else 'early'
        for o in row:
            acc.setdefault((o, kind, h), []).append(row[o])
print('sec/episode %.2f' % ((time.time() - t0) / 20))
for k in sorted(acc):
    v = np.array(acc[k])
    print('%-20s %-8s %-6s n=%6d mean %7.1f  q10 %7.1f q50 %7.1f q90 %7.1f  frac0 %.2f' % (k + (len(v), v.mean(), *np.percentile(v, [10, 50, 90]), (v == 0).mean())))
