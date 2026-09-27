"""Per written speed-step gain of TR-S1 by run segment, and written fraction on category_mimic 4,000-step schedules."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'src')
from speedlab import *  # noqa

fn = trs1()
fnp = trs1(a=39.84814022981446, b=-0.7273208603044644)
for label, f in (('DEPLOY', fn), ('PRE', fnp)):
    print('==', label)
    for r, p, c in zip(runs, preds, CTX):
        new = f(r, p, c)
        for o in SP:
            w = new[o] != p[o]
            if not w.any():
                continue
            d = score_rows(new[o], r, o) - score_rows(p[o], r, o)
            # split by contiguous segments
            idx = np.where(w)[0]
            segs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
            for s in segs:
                print(f"  {r['exp']:14s} {o} t{s[0]+1}-{s[-1]+1} n{len(s):3d} q2 {c['q2'][s[0]]:.2f} truth {np.nanmean(r['y'][o][s]):5.1f} base {p[o][s].mean():5.1f} law {new[o][s].mean():5.1f}  dscore/step {np.nanmean(d[s]):+.3f}")
