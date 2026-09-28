"""R6 probe: conditional refit of the incentive-expectation state (tauE, kE, k1) of st3; motivation E103L t1070-1150
(seeding campaign after a 64-step incentive hold over-predicted by +24 a / +17 b) and E101A. CV on W1 / W2."""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0

base = T0.scores(TH0)
print('base', {k: round(v, 4) for k, v in base.items()}, flush=True)
for free in (['tauE', 'kE'], ['tauE', 'kE', 'k1']):
    x0 = [TH0[k] for k in free]
    lo = [{'tauE': 1.0, 'kE': 1e-4, 'k1': 1e-4}[k] for k in free]
    hi = [{'tauE': 1000.0, 'kE': 2.0, 'k1': 0.5}[k] for k in free]
    for keys in (['runs'], ['runs', 'w1', 'w2']):
        th, cost = T0.fit(free, keys, x0=x0, lo=lo, hi=hi)
        sc = T0.scores(th)
        print(f"{','.join(free):14s} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in free},
              {k: round(sc[k] - base[k], 4) for k in sc}, flush=True)
