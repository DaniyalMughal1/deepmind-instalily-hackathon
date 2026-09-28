"""R5 lane: LOIO of the sell-off stock grid (held instance chosen on the other two, W1 reported) and the tax-side swap
(irdom side 'both') alone and on top of the sell-off stock, vs the R4 base at sigma 6.5 per run / segment. Read-only."""
import itertools
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r5_harness as H  # noqa: E402
import r5_selloff_grid as G  # noqa: E402

GRID = list(itertools.product((0.5, 0.8), (50, 75, 100), (10.0, 15.0), (5.0, 10.0)))
TR = ('E102A', 'E102B', 'E103L')
for held in TR:
    tr = [k for k in TR if k != held]
    best = max(GRID, key=lambda p: np.mean([G.gain(p, G.INST[k]) for k in tr]))
    print(f'LOIO held {held}: best {best} train {np.mean([G.gain(best, G.INST[k]) for k in tr]):+.4f} HELD {G.gain(best, G.INST[held]):+.4f} W1 {G.gain(best, G.INST["W1"]):+.4f}')

PRM = (0.8, 75, 10.0, 10.0)
mb = json.loads(json.dumps(H.BMODEL))
for s in mb['structure']:
    if s['kind'] == 'market_price_irdom':
        s['side'] = 'both'
TB = {r['run_id']: np.asarray(H.BMOD.forecast(mb, list(r['actions']), dict(r['initial']))['price'], float) for r in H.RUNS}
H.compare(lambda r, o: o['price'] - G.D(r, *PRM), 'price', tag='A selloff')
H.compare(lambda r, o: TB[r['run_id']], 'price', tag='B taxside alone')
H.compare(lambda r, o: TB[r['run_id']] - G.D(r, *PRM), 'price', tag='B taxside on A')
