"""R5 lane: sell-off stock propagated to volume: the deployed market_trade_stock re-run on (irdom-swapped l2v0 price
- k_v * D) with the true actions, vs the R4 base volume at sigma 0.5. Read-only."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r5_harness as H  # noqa: E402
import r5_selloff_grid as G  # noqa: E402

PRM = (0.8, 75, 10.0, 10.0)
st = [s for s in H.BMODEL['structure'] if s['kind'] == 'market_trade_stock'][0]
lay = H.BMOD._LAYERS['market_trade_stock']
root = json.loads(json.dumps(H.BMODEL)); root['structure'] = []


def swapped(acts):
    out = []
    for x in acts:
        a = min(max(float(x['interest_rate']), 0), .1) / .1; b = min(max(float(x['transaction_tax']), 0), .05) / .05
        u = a - b; g = min(max((u - 0.4) / 0.4, 0.0), 1.0)
        out.append({'interest_rate': a * .1, 'transaction_tax': (b + u * g) * .05})
    return out


RAW = {r['run_id']: np.asarray(H.BMOD.forecast(root, swapped(r['actions']), dict(r['initial']))['price'], float) for r in H.RUNS}
for kv in (0.0, 0.5, 1.0):
    def f(r, o, kv=kv):
        return lay(st, list(r['actions']), dict(r['initial']), {'price': RAW[r['run_id']] - kv * G.D(r, *PRM), 'volume': o['volume']})['volume']
    H.compare(f, 'volume', tag=f'vol kv={kv}')
