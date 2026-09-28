"""R4 lane: interest-coordinate probe. Price of the R3 base recomputed on a schedule where the tax is replaced by the
tax that puts the action back on the corridor at the SAME interest rate (tax := ir * 0.05/0.1), i.e. the hypothesis that
the price level follows interest only (tax-only holds do not move the price; interest-only holds move it like p).
Variants: full swap; swap only where tax > ir (tax-dominant); swap only where ir > tax. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H


def swapped(r, mode):
    acts = []
    for x in r['actions']:
        a = min(max(float(x['interest_rate']), 0), .1) / .1; b = min(max(float(x['transaction_tax']), 0), .05) / .05
        nb = b
        if mode == 'full' or (mode == 'taxdom' and b > a) or (mode == 'irdom' and a > b):
            nb = a
        acts.append({'interest_rate': a * .1, 'transaction_tax': nb * .05})
    return acts


def fn(mode):
    def f(r, o):
        return np.asarray(H.BMOD.forecast(H.BMODEL, swapped(r, mode), dict(r['initial']))['price'], float)
    return f


if __name__ == '__main__':
    for mode in ('full', 'taxdom', 'irdom'):
        H.compare(fn(mode), 'price', tag='ircoord ' + mode)
