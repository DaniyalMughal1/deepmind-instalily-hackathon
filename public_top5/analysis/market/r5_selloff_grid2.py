"""R5 lane: sell-off stock grid extended to slower build-up (tau_s 10..30) with LOIO over the 3 interest-only instances
(held chosen on the other two); per-instance and W1 gains at sigma 6.5 vs the R4 base. Read-only."""
import itertools
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r5_selloff_grid as G  # noqa: E402

GRID = list(itertools.product((0.5, 0.8, 1.2), (50, 75, 100), (10.0, 12.0, 15.0), (10.0, 15.0, 20.0, 30.0)))
TAB = {p: {k: G.gain(p, f) for k, f in G.INST.items()} for p in GRID}
TR = ('E102A', 'E102B', 'E103L')
for held in TR:
    tr = [k for k in TR if k != held]
    best = max(GRID, key=lambda p: np.mean([TAB[p][k] for k in tr]))
    sys.stdout.write(f'LOIO held {held}: best {best} train {np.mean([TAB[best][k] for k in tr]):+.4f} HELD {TAB[best][held]:+.4f} W1 {TAB[best]["W1"]:+.4f}\n')
rows = sorted(GRID, key=lambda p: -min(TAB[p][k] for k in TR))
for p in rows[:12]:
    sys.stdout.write(str(p) + ' ' + ' '.join(f'{k}:{v:+.4f}' for k, v in TAB[p].items()) + '\n')
