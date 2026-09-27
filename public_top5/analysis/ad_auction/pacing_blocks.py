"""Per constant-action block: rows where the reach spend binds (f<1), truth vs base vs throttled win/conv."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/ad_auction')
sys.argv = ['x']
exec(open('public_top5/analysis/ad_auction/pacing.py').read().split("print('spend replica ok')")[0])
for R in rows:
    r = R['run']
    A = r['actions']
    s0 = 0
    for i in range(1, r['T'] + 1):
        if i == r['T'] or A[i] != A[s0]:
            f = R['f'][s0:i]
            if (f < 0.999).any():
                w = R['p']['win_rate'][s0:i]
                y = r['y']['win_rate'][s0:i]
                c = R['p']['conversions'][s0:i]
                yc = r['y']['conversions'][s0:i]
                a = A[s0]
                line = f"{r['exp']:6s} t{s0+1:5d}-{i:5d} bid {a['bid']:.2f} cap {a['budget_cap']:6.1f} br {a['targeting_breadth']:.2f} nbind {(f<.999).sum():3d} fmean {f.mean():.2f} | win y {np.nanmean(y):.3f} base {w.mean():.3f}"
                for g in (0.5, 0.75, 1.0):
                    line += f" g{g}:{(w*f**g).mean():.3f}"
                sc = lambda z: np.nanmean(1 / (1 + np.abs(z - y) / sig['win_rate']))
                line += f" | dscore g.5 {sc(w*f**.5)-sc(w):+.3f} g1 {sc(w*f)-sc(w):+.3f} | conv y {np.nanmean(yc):.2f} base {c.mean():.2f}"
                print(line)
            s0 = i
