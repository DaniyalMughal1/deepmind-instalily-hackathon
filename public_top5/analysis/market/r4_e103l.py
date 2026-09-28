"""R4 lane: E103L (+W1) segment table for the R3 base: per segment mean truth / pred / error for price, volume, depth,
first-10-step and last-10-step means. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R3/market'
EXP = sys.argv[2] if len(sys.argv) > 2 else 'E103L'
runs = [r for r in L.load_runs('market') if r['exp'] == EXP]
for r in runs:
    p = L.predict(BASE, r)
    ir = np.array([a['interest_rate'] for a in r['actions']]) / .1; tx = np.array([a['transaction_tax'] for a in r['actions']]) / .05
    s0 = 0
    print('t0-t1   ir   tax |  price truth/pred (first10, last10) | vol truth/pred last10 | depth truth/pred last10')
    for i in range(1, r['T'] + 1):
        if i == r['T'] or ir[i] != ir[s0] or tx[i] != tx[s0]:
            a, b = s0, i
            f = slice(a, min(a + 10, b)); l = slice(max(a, b - 10), b)
            y, q = r['y'], p
            print(f"{a+1:4d}-{b:4d} {ir[a]:.2f} {tx[a]:.2f} | {np.nanmean(y['price'][f]):6.1f}/{np.mean(q['price'][f]):6.1f}  {np.nanmean(y['price'][l]):6.1f}/{np.mean(q['price'][l]):6.1f}"
                  f" | {np.nanmean(y['volume'][l]):5.2f}/{np.mean(q['volume'][l]):5.2f} | {np.nanmean(y['depth'][l]):6.1f}/{np.mean(q['depth'][l]):6.1f}")
            s0 = i
