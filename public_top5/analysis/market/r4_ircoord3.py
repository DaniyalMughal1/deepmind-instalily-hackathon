"""R4 lane: interest-coordinate swap restricted to single-control-like states (|u| > th, u = a - b), both directions or
one, alone and on top of the reset anchor. Per-run / per-segment deltas vs the R3 base. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
import r4_ucorr as UC  # noqa: E402


def swap(acts, th, side):
    out = []
    for x in acts:
        a = min(max(float(x['interest_rate']), 0), .1) / .1; b = min(max(float(x['transaction_tax']), 0), .05) / .05
        u = a - b
        nb = b
        if abs(u) > th and (side == 'both' or (side == 'ir' and u > 0) or (side == 'tax' and u < 0)):
            nb = a
        out.append({'interest_rate': a * .1, 'transaction_tax': nb * .05})
    return out


def fn(th, side, anchor=False):
    def f(r, o):
        p = np.asarray(H.BMOD.forecast(H.BMODEL, swap(r['actions'], th, side), dict(r['initial']))['price'], float)
        return p + (UC.anchor(r, o['price'], 20.57) if anchor else 0)
    return f


if __name__ == '__main__':
    for anc in (False, True):
        for th in (0.3, 0.5, 0.7):
            for side in ('both', 'ir', 'tax'):
                H.compare(fn(th, side, anc), 'price', tag=f"{'anch+' if anc else ''}swap |u|>{th} {side}")
    H.compare(lambda r, o: o['price'] + UC.anchor(r, o['price'], 20.57), 'price', tag='anchor only')
