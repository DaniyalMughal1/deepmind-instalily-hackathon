"""R4 lane: public-consistency of base-shaped truths. T1 = st6 + c (the corridor-coordinate base itself, shifted);
T2 = the same chain evaluated on the interest coordinate (tax := ir*0.5, i.e. the action moved onto the corridor at the
same interest rate) + c; T3 = T2 only where tax > ir (tax-neutral price), else T1. Implied public price deltas of the
desat layer and the +2/+4 knobs vs the observed (+0.0312, +0.0126, -0.0054). Read-only."""
import json
import sys

import numpy as np

sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
import r4_pubconsist as PC  # noqa: E402
import r4_pubscan as PS  # noqa: E402


def swap(acts, mode):
    out = []
    for x in acts:
        a = min(max(float(x['interest_rate']), 0), .1) / .1; b = min(max(float(x['transaction_tax']), 0), .05) / .05
        nb = a if (mode == 'full' or (mode == 'taxdom' and b > a) or (mode == 'irdom' and a > b)) else b
        out.append({'interest_rate': a * .1, 'transaction_tax': nb * .05})
    return out


if __name__ == '__main__':
    st6m = PC.variant_models()['st6']
    for fam in sys.argv[1:] or ['mimic', 'runner']:
        eps, st2, st6 = PS.cache(fam)
        sw = {m: np.array([np.asarray(H.BMOD.forecast(st6m, swap(acts, m), {'price': y0, 'volume': 100.0, 'depth': 100.0})['price'], float)
                           for kind, acts, y0 in eps]) for m in ('full', 'taxdom', 'irdom')}
        kinds = np.array([e[0] for e in eps])
        for c in (1.0, 2.0, 3.0):
            for name, T in (('T1 base', st6 + c), ('T2 ircoord full', sw['full'] + c), ('T3 taxdom', sw['taxdom'] + c), ('T4 irdom', sw['irdom'] + c)):
                print(fam, f'c={c}', name.ljust(16), PS.implied(list(T), eps, st2, st6), flush=True)
        print('  mean |T2 - st6| by kind:', {k: round(float(np.abs(sw['full'][kinds == k] - st6[kinds == k]).mean()), 2) for k in sorted(set(kinds))})
        print('  mean |T3 - st6| by kind:', {k: round(float(np.abs(sw['taxdom'][kinds == k] - st6[kinds == k]).mean()), 2) for k in sorted(set(kinds))})
    print('OBSERVED desat +0.0312, +2 +0.0126, +4 -0.0054')
