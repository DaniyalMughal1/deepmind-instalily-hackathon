"""R4 lane: per-run / per-observable local scores of the NEW public-max base (R3) at public-like sigma
(price 6.5, volume 0.5, depth 9), with the schedule of each run summarised as segments. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R3/market'
SIG = {'price': 6.5, 'volume': 0.5, 'depth': 9.0}
runs = L.load_runs('market')
for r in runs:
    p = L.predict(BASE, r)
    sc = {o: 1 / (1 + np.abs(p[o] - r['y'][o]) / SIG[o]) for o in SIG}
    ir = np.array([a['interest_rate'] for a in r['actions']]); tx = np.array([a['transaction_tax'] for a in r['actions']])
    seg, s0 = [], 0
    for i in range(1, r['T'] + 1):
        if i == r['T'] or ir[i] != ir[s0] or tx[i] != tx[s0]:
            seg.append((s0 + 1, i, round(ir[s0] / .1, 2), round(tx[s0] / .05, 2))); s0 = i
    print(f"{r['exp']:7s} {r['run_id'][:6]} T={r['T']:5d} init=" + ','.join(f"{r['initial'][o]:.1f}" for o in SIG) +
          '  ' + ' '.join(f"{o}:{np.nanmean(sc[o]):.3f}" for o in SIG) + f"  nseg={len(seg)}")
    if len(seg) <= 14:
        print('      segs(t0,t1,ir/p,tax/p):', seg)
