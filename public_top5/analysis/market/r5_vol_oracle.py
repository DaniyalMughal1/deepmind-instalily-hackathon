"""R4 lane: how much of the volume error is inherited from the price path? Recompute the deployed market_trade_stock
volume with (a) the l2v0 raw price (deployed), (b) the final base price (desat + knob), (c) the TRUE price (oracle,
noise-smoothed by a 5-step centred mean). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market'); import r5_harness as H
st = [s for s in H.BMODEL['structure'] if s['kind'] == 'market_trade_stock'][0]
lay = H.BMOD._LAYERS['market_trade_stock']
def vol_from(price):
    def f(r, o):
        return lay(st, list(r['actions']), dict(r['initial']), {'price': price(r, o), 'volume': o['volume']})['volume']
    return f
def smooth(y):
    y = np.where(np.isnan(y), np.nanmean(y), y)
    k = np.ones(5) / 5
    return np.convolve(np.pad(y, 2, mode='edge'), k, mode='valid')
H.compare(vol_from(lambda r, o: o['price']), 'volume', tag='final base price')
H.compare(vol_from(lambda r, o: smooth(r['y']['price'])), 'volume', tag='oracle true price (smoothed)')
