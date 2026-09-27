"""Per-run, per-observable local scores (public-like sigma: price 6.5, volume 0.5, depth 9) for base vs candidates,
split t<=1150 / t>1150 (W1). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
SIG = {'price': 6.5, 'volume': 0.5, 'depth': 9.0}
runs = L.load_runs('market')
F = {'base': 'models/release/top5/R1/market'}
for c in ('depth_exp', 'price_y0anchor', 'price_ir_selloff'):
    F[c] = 'models/release/top5/cand/market/' + c
S = {}
for k, f in F.items():
    for r in runs:
        p = L.predict(f, r)
        for o in SIG:
            s = 1 / (1 + np.abs(p[o] - r['y'][o]) / SIG[o])
            S[(k, r['exp'], o, 'pre')] = float(np.nanmean(s[r['t'] <= 1150]))
            if r['T'] > 1150:
                S[(k, r['exp'], o, 'W1')] = float(np.nanmean(s[r['t'] > 1150]))
for c in F:
    if c == 'base':
        continue
    print('==', c, '(delta vs base; system-equivalent = mean over 3 observables)')
    for r in runs:
        for seg in ('pre', 'W1'):
            if (c, r['exp'], 'price', seg) not in S:
                continue
            d = {o: S[(c, r['exp'], o, seg)] - S[('base', r['exp'], o, seg)] for o in SIG}
            print(f"  {r['exp']:6s} {seg:3s} " + ' '.join(f'{o}:{v:+.4f}' for o, v in d.items()) + f"  sys {np.mean(list(d.values())):+.4f}")
