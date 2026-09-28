"""R5 lane: price truth vs R4 base vs r5_selloff20 on the three interest-only instances (every 5th step). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L  # noqa: E402
for r in L.load_runs('market'):
    if r['exp'] not in ('E102A', 'E102B', 'E103L'):
        continue
    b = L.predict('models/release/top5/R4/market', r)['price']; c = L.predict('models/release/top5/cand5/market/r5_selloff20', r)['price']
    idx = range(0, 75, 5) if r['exp'] != 'E103L' else range(780, 1150, 15)
    sys.stdout.write(r['exp'] + ' t:truth/base/A ' + ' '.join(f"{i + 1}:{r['y']['price'][i]:.0f}/{b[i]:.0f}/{c[i]:.0f}" for i in idx) + '\n')
