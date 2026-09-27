"""Local check of the y0 price anchor p + (y0 - p[0]) * clip((t_end - t)/(t_end - t_flat), 0, 1) on t <= 100 rows (sigma 6.5).
Leave-one-run-out view: per-run gains for each shape. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = 'models/release/top5/R1/market'
runs = L.load_runs('market'); SIG = 6.5
P = {r['run_id']: L.predict(BASE, r)['price'] for r in runs}
def sc(p, r, m): return 1 / (1 + np.abs(p - r['y']['price'])[m] / SIG)
print('run      base(t<=100)', ' '.join(f'{a}-{b}' for a, b in ((10, 40), (15, 55), (15, 60), (10, 50), (5, 45), (20, 70))))
tot = {}
for r in runs:
    p = P[r['run_id']]; m = (r['t'] <= 100)
    b = sc(p, r, m).mean(); row = []
    for a, e in ((10, 40), (15, 55), (15, 60), (10, 50), (5, 45), (20, 70)):
        g = np.clip((e - r['t']) / (e - a), 0, 1)
        q = p + (r['initial']['price'] - p[0]) * g
        v = sc(q, r, m).mean() - b; row.append(v); tot.setdefault((a, e), []).append(v)
    print(r['exp'].ljust(6), '%.4f' % b, ' '.join('%+.4f' % v for v in row))
print('mean gain on t<=100 rows:', {f'{a}-{e}': round(float(np.mean(v)), 4) for (a, e), v in tot.items()})
