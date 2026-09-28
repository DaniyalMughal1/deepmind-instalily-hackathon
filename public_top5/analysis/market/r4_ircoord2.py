"""R4 lane: interest-coordinate swap re-tested ON TOP of the reset anchor (tau 20.6), so the base's P1-shaped start
(price 107 at t=1 for every reset) no longer confounds the short runs. Per-segment view of the E103L off-corridor
stretches. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H
import r4_ircoord as IC
import r4_ucorr as UC


def anch(r, o):
    return o['price'] + UC.anchor(r, o['price'], 20.57)


def combo(mode):
    f = IC.fn(mode)
    def g(r, o):
        p = f(r, o)
        return p + UC.anchor(r, o['price'], 20.57)
    return g


H.compare(anch, 'price', tag='anchor only')
for mode in ('full', 'taxdom', 'irdom'):
    H.compare(combo(mode), 'price', tag='anchor + ircoord ' + mode)
E = [r for r in H.RUNS if r['exp'] == 'E103L'][0]
o = H.BASE_OUT[E['run_id']]
y = E['y']['price']
pa = anch(E, o); pt = combo('taxdom')(E, o); pf = combo('full')(E, o)
for a, b in ((757, 771), (772, 786), (787, 801), (802, 816), (847, 877), (878, 905), (1079, 1089), (1090, 1131)):
    sl = slice(a - 1, b)
    print(f'{a}-{b}: truth {np.nanmean(y[sl]):6.1f} anchor-base {pa[sl].mean():6.1f} +taxdom {pt[sl].mean():6.1f} +full {pf[sl].mean():6.1f}')
