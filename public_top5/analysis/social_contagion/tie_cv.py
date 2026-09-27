"""Cross-checks for the tie->a mechanism (no delay): which free set, which training rows; out-of-sample W1 / W2."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0

base = T0.scores(TH0)
print('base', {k: round(v, 4) for k, v in base.items()})
sets = {
    'tb,tauT (ta=0; Sat lane)': (['tb', 'tauT'], [TH0['tb'], TH0['tauT']], [1e-6, 5.0], [1.0, 1000.0]),
    'ta,tb,tauT': (['ta', 'tb', 'tauT'], [0.003, TH0['tb'], TH0['tauT']], [1e-6, 1e-6, 5.0], [1.0, 1.0, 1000.0]),
    'ta,tb': (['ta', 'tb'], [0.003, TH0['tb']], [1e-6, 1e-6], [1.0, 1.0]),
    'ta': (['ta'], [0.003], [1e-6], [1.0]),
}
for name, (free, x0, lo, hi) in sets.items():
    for keys in (['runs', 'w1'], ['runs', 'w2'], ['runs', 'w1pre'], ['runs', 'w1', 'w2']):
        th, cost = T0.fit(free, keys, x0=x0, lo=lo, hi=hi)
        sc = T0.scores(th)
        print(f"{name:26s} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in free}, {k: round(sc[k] - base[k], 4) for k in sc})
