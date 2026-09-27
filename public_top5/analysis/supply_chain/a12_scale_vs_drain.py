"""How much of the public retail-scale gain (x1 -> x0.85 -> x0.70: +0.0030 retail each) can the drain rows explain?
Test-like proxy: rows MULT 0 zeroes (r-holds +80 .. +1.5L after a load) with truth 0 there."""
import sys, json
sys.path.insert(0, 'public_top5/analysis/supply_chain'); sys.path.insert(0, 'build')
import numpy as np
from common import MODEL, MOD, SIG, variant
from _runner import schedule

meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
v0 = variant(lambda m: m['structure'][0].__setitem__('MULT', 0.0))
st2 = variant(lambda m: m['structure'].pop())         # no pub_knob: st2 retail
rng = np.random.default_rng(20260927)
S = SIG['inventory_retail']
g = {a: 0.0 for a in (1.0, 0.85, 0.7, 0.55, 0.4)}
N = 0
for ep in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    p = MOD.forecast(st2, sch, init)['inventory_retail']
    z = MOD.forecast(v0, sch, init)['inventory_retail']
    rows = (z == 0) & (MOD.forecast(MODEL, sch, init)['inventory_retail'] > 0)
    N += 4000
    for a in g:
        g[a] += float(np.sum(1 / (1 + a * p[rows] / S)))
print('drain rows fraction %.3f' % (rows.mean()))
b = g[1.0]
for a in g:
    print('scale %.2f: retail gain on drain rows (truth 0) vs x1.0: %+.4f' % (a, (g[a] - b) / N))
