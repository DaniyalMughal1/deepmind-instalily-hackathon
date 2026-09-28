"""R4 lane: public exposure of candidate mechanisms on synthetic 4,000-step episodes (no truth): mean |delta| and share
of steps with |delta| > 1 / > 3 for price (and volume), per category, for the reset anchor and the interest-dominant
swap (ramp 0.4 -> 0.8). Families: mimic (Shadow category_mimic), mimic1 (single-control order episodes), runner."""
import json
import sys

import numpy as np

sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402
import r4_pubconsist as PC  # noqa: E402


def swap_ramp(acts, lo=0.4, hi=0.8, side='ir'):
    out = []
    for x in acts:
        a = min(max(float(x['interest_rate']), 0), .1) / .1; b = min(max(float(x['transaction_tax']), 0), .05) / .05
        u = a - b
        g = min(max((abs(u) - lo) / (hi - lo), 0.0), 1.0)
        if side == 'ir' and u <= 0:
            g = 0.0
        out.append({'interest_rate': a * .1, 'transaction_tax': (b + (a - b) * g) * .05})
    return out


def anchor(p, y0, tau=20.57):
    t = np.arange(1, len(p) + 1, dtype=float)
    return (y0 - p[0]) * (1 + t / tau) * np.exp(-t / tau)


if __name__ == '__main__':
    for fam in sys.argv[1:] or ['mimic', 'mimic1', 'runner']:
        eps = PC.episodes(fam)
        acc = {}
        for kind, acts, y0 in eps:
            init = {'price': y0, 'volume': 100.0, 'depth': 100.0}
            b = H.BMOD.forecast(H.BMODEL, acts, init)
            s = H.BMOD.forecast(H.BMODEL, swap_ramp(acts), init)
            dA = anchor(np.asarray(b['price']), y0)
            dS = np.asarray(s['price']) - np.asarray(b['price'])
            for tag, d in (('anchor', dA), ('irdom', dS)):
                k = (kind, tag)
                acc.setdefault(k, []).append((np.abs(d).mean(), (np.abs(d) > 1).mean(), (np.abs(d) > 3).mean(), d.mean()))
        for (kind, tag), v in sorted(acc.items()):
            v = np.array(v)
            print(f'{fam:7s} {kind:12s} {tag:7s} mean|d| {v[:,0].mean():.3f}  >1 {v[:,1].mean():.3f}  >3 {v[:,2].mean():.3f}  mean d {v[:,3].mean():+.3f}')
