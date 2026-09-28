"""R4 lane: 4,000-step behaviour of the R4 candidates on exact-bound schedules (no truth): price / volume at selected
steps for r, p, ir-only, tax-only, midpoint, ir-only<->tax-only alternation (200-step blocks), from y0 = 100. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L  # noqa: E402

F = {'base': 'models/release/top5/R3/market', 'irdom': 'models/release/top5/cand4/market/r4_irdom',
     'anchor': 'models/release/top5/cand4/market/r4_anchor', 'ircoord2': 'models/release/top5/cand4/market/r4_ircoord2'}
S = {'r': [(0.0, 0.0)] * 4000, 'p': [(0.1, 0.05)] * 4000, 'ir-only': [(0.1, 0.0)] * 4000, 'tax-only': [(0.0, 0.05)] * 4000,
     'mid': [(0.05, 0.025)] * 4000, 'ir0.8/tax0.1': [(0.08, 0.005)] * 4000,
     'alt ir/tax 200': sum([[(0.1, 0.0)] * 200 + [(0.0, 0.05)] * 200 for _ in range(10)], []),
     'r100 ir50 r': [(0.0, 0.0)] * 100 + [(0.1, 0.0)] * 50 + [(0.0, 0.0)] * 3850}
T = (1, 20, 60, 120, 200, 400, 1000, 2000, 3999)
init = {'price': 100.0, 'volume': 100.0, 'depth': 100.0}
for name, s in S.items():
    acts = [{'interest_rate': a, 'transaction_tax': b} for a, b in s]
    print(name)
    for k, f in F.items():
        rows = L.load(f).predict(dict(init), acts, {})
        p = np.array([r['price'] for r in rows]); v = np.array([r['volume'] for r in rows])
        print(f'   {k:9s} price ' + ' '.join(f'{p[t - 1]:6.1f}' for t in T) + '  | vol@' + ' '.join(f'{v[t - 1]:.2f}' for t in (60, 200, 3999)))
