"""R4 lane: reset anchor propagated to volume. The deployed market_trade_stock reads the l2v0 price (before desat and
knob); here its price input is the l2v0 price + the anchor D(t) = (y0 - p1) h(t), h critically damped (tau), so the
volume sees the anchored price speed. Price gain and volume gain reported separately, per run and t-window. Read-only."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
import r4_ucorr as UC  # noqa: E402

m_l2 = json.loads(json.dumps(H.BMODEL)); m_l2['structure'] = [s for s in m_l2['structure'] if s['kind'] in ('market_depth', 'market_depth_expsat')]
st = [s for s in H.BMODEL['structure'] if s['kind'] == 'market_trade_stock'][0]
lay = H.BMOD._LAYERS['market_trade_stock']
L2 = {r['run_id']: np.asarray(H.BMOD.forecast(m_l2, list(r['actions']), dict(r['initial']))['price'], float) for r in H.RUNS}


def vol_anch(tau, damp=1.0):
    def f(r, o):
        p = L2[r['run_id']]
        d = UC.anchor(r, o['price'], tau) * damp
        return lay(st, list(r['actions']), dict(r['initial']), {'price': p + d, 'volume': o['volume']})['volume']
    return f


def price_anch(tau):
    return lambda r, o: o['price'] + UC.anchor(r, o['price'], tau)


for tau in (17.0, 20.57, 25.0):
    H.compare(price_anch(tau), 'price', tag=f'price anchor tau {tau}')
    H.compare(vol_anch(tau), 'volume', tag=f'volume via anchored price tau {tau}')
# t-window view for tau 20.57
for lo, hi in ((1, 10), (11, 40), (41, 100), (101, 200)):
    dp, dv, n = 0.0, 0.0, 0
    for r in H.RUNS:
        o = H.BASE_OUT[r['run_id']]
        m = (r['t'] >= lo) & (r['t'] <= hi) & ~np.isnan(r['y']['price'])
        if not m.any():
            continue
        pa = price_anch(20.57)(r, o); va = vol_anch(20.57)(r, o)
        y, yv = r['y']['price'], r['y']['volume']
        dp += float(np.sum((1 / (1 + np.abs(pa - y) / 6.5) - 1 / (1 + np.abs(o['price'] - y) / 6.5))[m]))
        dv += float(np.sum((1 / (1 + np.abs(va - yv) / .5) - 1 / (1 + np.abs(o['volume'] - yv) / .5))[m]))
        n += int(m.sum())
    print(f't {lo}-{hi}: rows {n} price per-row gain {dp / n:+.4f} volume per-row gain {dv / n:+.4f}')
