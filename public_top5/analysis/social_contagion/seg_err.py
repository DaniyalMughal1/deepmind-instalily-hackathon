"""Per-run, per-segment (constant-action holds) error table for social_contagion base."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le

F = sys.argv[1] if len(sys.argv) > 1 else 'models/release/best_public/social_contagion'
runs = le.load_runs('social_contagion')
sig = le.sigmas(runs)
for r in runs:
    p = le.predict(F, r)
    A = r['actions']
    # segments of constant action
    segs = []
    s0 = 0
    for i in range(1, r['T'] + 1):
        if i == r['T'] or A[i] != A[s0]:
            segs.append((s0, i))
            s0 = i
    print(f"== {r['exp']} {r['run_id'][:6]} T={r['T']} init={ {k: round(v,1) for k,v in r['initial'].items()} }")
    for a, b in segs:
        act = A[a]
        row = [f"t{a+1:5d}-{b:5d}", ' '.join(f"{k[:3]}={v:.2f}" for k, v in act.items())]
        for o in r['y']:
            e = p[o][a:b] - r['y'][o][a:b]
            sc = 1 / (1 + np.abs(e) / sig[o])
            row.append(f"{o[-1]}: y {np.nanmean(r['y'][o][a:b]):6.1f}->{r['y'][o][b-1]:6.1f} p {p[o][b-1]:6.1f} e {np.nanmean(e):+6.1f} s {np.nanmean(sc):.3f}")
        print('  '.join(row))
