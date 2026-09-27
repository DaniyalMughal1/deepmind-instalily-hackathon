"""Long-horizon behaviour of base (and tie refit) under constant holds: r, p, local-only, bridge-only, incentive-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0
th1 = dict(TH0, ta=0.00328, tb=0.00813, tauT=71.8707)
y0 = np.array([50.0, 38.0])
acts = {'r': (0, 0, 0), 'p': (9, 2, .6), 's4.5 i1 b.3': (4.5, 1, .3), 'local s9': (9, 0, 0), 'bridge s9 b1': (9, 0, 1),
        'inc2 only': (0, 2, 0), 's5 b.5': (5, 0, .5)}
for name, a in acts.items():
    U = np.tile(np.array(a, float), (4000, 1))
    for tag, th in (('base', TH0), ('tie', th1)):
        P = T0.simulate(th, U, y0)
        print(f"{name:14s} {tag:4s} " + ' '.join(f"t{t}:{P[t-1,0]:5.0f}/{P[t-1,1]:4.0f}" for t in (50, 100, 200, 400, 1000, 2000, 4000)))
# r hold after a 60-step p pulse
U = np.zeros((4000, 3)); U[100:160] = (9, 2, .6)
for tag, th in (('base', TH0), ('tie', th1)):
    P = T0.simulate(th, U, y0)
    print(f"{'p60 then r':14s} {tag:4s} " + ' '.join(f"t{t}:{P[t-1,0]:5.0f}/{P[t-1,1]:4.0f}" for t in (100, 160, 200, 260, 400, 1000, 4000)))
U = np.zeros((4000, 3)); U[100:145] = (9, 0, 1)
for tag, th in (('base', TH0), ('tie', th1)):
    P = T0.simulate(th, U, y0)
    print(f"{'br45 then r':14s} {tag:4s} " + ' '.join(f"t{t}:{P[t-1,0]:5.0f}/{P[t-1,1]:4.0f}" for t in (100, 145, 175, 200, 260, 400, 1000, 4000)))
