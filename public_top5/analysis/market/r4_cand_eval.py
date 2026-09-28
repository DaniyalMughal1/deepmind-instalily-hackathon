"""R4 lane: folder-level local evaluation of the built R4 candidates vs the R3 base (localeval.predict, i.e. through
predict()), per run / per segment / per observable at public-like sigma (price 6.5, volume 0.5, depth 9), plus the
system-equivalent (mean over the 3 observables). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L  # noqa: E402

SIG = {'price': 6.5, 'volume': 0.5, 'depth': 9.0}
BASE = 'models/release/top5/R3/market'
CANDS = sys.argv[1:] or ['models/release/top5/cand4/market/r4_irdom', 'models/release/top5/cand4/market/r4_anchor',
                         'models/release/top5/cand4/market/r4_ircoord2']
runs = L.load_runs('market')
SEGS = {'short': lambda r: np.full(r['T'], r['T'] <= 300), 'E103L<=800': lambda r: (r['t'] <= 800) & (r['exp'] == 'E103L'),
        'E103L801-1150': lambda r: (r['t'] > 800) & (r['t'] <= 1150) & (r['exp'] == 'E103L'), 'W1': lambda r: r['t'] > 1150}
B = {r['run_id']: L.predict(BASE, r) for r in runs}
for c in CANDS:
    P = {r['run_id']: L.predict(c, r) for r in runs}
    print('==', c.split('/')[-1])
    tot = {}
    for o in SIG:
        sb, sc, per, seg = [], [], [], {}
        for r in runs:
            y = r['y'][o]; m = ~np.isnan(y)
            b = 1 / (1 + np.abs(B[r['run_id']][o] - y) / SIG[o]); a = 1 / (1 + np.abs(P[r['run_id']][o] - y) / SIG[o])
            sb.append(b[m]); sc.append(a[m]); per.append(f"{r['exp']}:{a[m].mean() - b[m].mean():+.4f}")
            for k, f in SEGS.items():
                mk = f(r) & m
                if mk.any():
                    seg.setdefault(k, [0.0, 0]); seg[k][0] += float((a - b)[mk].sum()); seg[k][1] += int(mk.sum())
        d = float(np.concatenate(sc).mean() - np.concatenate(sb).mean()); tot[o] = d
        print(f'  {o:6s} pooled {d:+.4f} | ' + ' '.join(per) + ' | ' + ' '.join(f'{k}:{v[0] / v[1]:+.4f}' for k, v in seg.items()))
    print(f'  system-equivalent (mean of 3 obs) {np.mean(list(tot.values())):+.4f}')
