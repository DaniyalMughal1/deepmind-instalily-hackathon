"""R4 lane: local 'hit efficiency' of each candidate = pooled local score gain per unit of mean |delta| (price, volume),
used to translate synthetic public exposure (r4_exposure) into an expected public gain. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L  # noqa: E402
SIG = {'price': 6.5, 'volume': 0.5}
runs = L.load_runs('market')
B = {r['run_id']: L.predict('models/release/top5/R3/market', r) for r in runs}
for c in ('r4_irdom', 'r4_anchor', 'r4_ircoord2'):
    P = {r['run_id']: L.predict('models/release/top5/cand4/market/' + c, r) for r in runs}
    for o in SIG:
        d, g = [], []
        for r in runs:
            y = r['y'][o]; m = ~np.isnan(y)
            d.append(np.abs(P[r['run_id']][o] - B[r['run_id']][o])[m])
            g.append((1 / (1 + np.abs(P[r['run_id']][o] - y) / SIG[o]) - 1 / (1 + np.abs(B[r['run_id']][o] - y) / SIG[o]))[m])
        d, g = np.concatenate(d), np.concatenate(g)
        md = d.mean()
        print(f'{c:12s} {o:6s} mean|d| {md:.4f} gain {g.mean():+.4f} efficiency {g.mean() / md if md else 0:+.4f} per unit; changed rows {np.mean(d > 1e-9):.3f}; gain on changed rows {g[d > 1e-9].mean() if (d > 1e-9).any() else 0:+.4f}')
