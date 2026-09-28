"""R4 lane: volume from a smoothed price path. The deployed market_trade_stock reads the l2v0 price, whose fast filters
(tau 1, 3) make a price-speed spike right after each control change (event study r4_vol_events: base volume 0.2-0.3 too
high 2-4 steps after unloading). Here its price input is EMA_tau(l2v0 price) (tau 2..8), or the l2v0 price delayed.
Volume deltas vs the R3 base per run / segment. Read-only."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402

m_l2 = json.loads(json.dumps(H.BMODEL)); m_l2['structure'] = [s for s in m_l2['structure'] if s['kind'] in ('market_depth', 'market_depth_expsat')]
st = [s for s in H.BMODEL['structure'] if s['kind'] == 'market_trade_stock'][0]
lay = H.BMOD._LAYERS['market_trade_stock']
L2 = {r['run_id']: np.asarray(H.BMOD.forecast(m_l2, list(r['actions']), dict(r['initial']))['price'], float) for r in H.RUNS}


def ema(x, tau):
    out, m = np.empty(len(x)), float(x[0])
    for i, v in enumerate(x):
        m += (v - m) / tau
        out[i] = m
    return out


def f(kind, tau):
    def g(r, o):
        p = L2[r['run_id']]
        if kind == 'ema':
            q = ema(p, tau)
        elif kind == 'final':
            q = o['price']
        else:
            q = np.concatenate([np.full(int(tau), p[0]), p[:-int(tau)]])
        return lay(st, list(r['actions']), dict(r['initial']), {'price': q, 'volume': o['volume']})['volume']
    return g


for tau in (2.0, 3.0, 5.0, 8.0):
    H.compare(f('ema', tau), 'volume', tag=f'vol from EMA{tau:.0f}(l2v0 price)')
H.compare(f('final', 0), 'volume', tag='vol from final base price')
