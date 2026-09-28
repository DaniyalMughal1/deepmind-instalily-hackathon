"""R4 lane: interest-dominant single-control swap (|u| > 0.5, u > 0 -> tax := ir-equivalent) propagated to volume:
the deployed market_trade_stock re-run on the swapped l2v0 price (its price speed); tax term keeps the TRUE tax.
Volume deltas vs R3 base per run / segment; also the 'both sides' swap. Read-only."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
import r4_ircoord3 as I3  # noqa: E402

m_l2 = json.loads(json.dumps(H.BMODEL)); m_l2['structure'] = [s for s in m_l2['structure'] if s['kind'] in ('market_depth', 'market_depth_expsat')]
st = [s for s in H.BMODEL['structure'] if s['kind'] == 'market_trade_stock'][0]
lay = H.BMOD._LAYERS['market_trade_stock']


def vol(side):
    def f(r, o):
        p = np.asarray(H.BMOD.forecast(m_l2, I3.swap(r['actions'], 0.5, side), dict(r['initial']))['price'], float)
        return lay(st, list(r['actions']), dict(r['initial']), {'price': p, 'volume': o['volume']})['volume']
    return f


for side in ('ir', 'both', 'tax'):
    H.compare(vol(side), 'volume', tag=f'volume via swapped l2v0 price ({side})')
