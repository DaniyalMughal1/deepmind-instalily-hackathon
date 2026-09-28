"""R5 base remaining local loss (1 - score) by observable x regime, all / late (t>1150) / W2, plus bias per cell,
and regime exposure on test-like 4,000-step schedules (category_mimic x4 + _runner.schedule)."""
import json
import sys
from collections import Counter
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'src')
sys.path.insert(0, 'build')
from r6lab import runs, preds, CTX, regime, score_rows, ctx  # noqa: E402

OBS = (('flow_a', 'a'), ('flow_b', 'b'), ('speed_a', 'a'), ('speed_b', 'b'))
tab, tot = {}, 0.0
for r, p, c in zip(runs, preds, CTX):
    for o, k in OBS:
        reg = regime(c, k)
        s = score_rows(p[o], r, o)
        ok = ~np.isnan(s)
        err = p[o] - r['y'][o]
        for g in np.unique(reg):
            for tag, sel in (('all', reg == g), ('late', (reg == g) & (r['t'] > 1150)), ('W2', (reg == g) & r['exp'].startswith('W2'))):
                sel = sel & ok
                if sel.sum():
                    d = tab.setdefault((o, g, tag), [0, 0.0, 0.0])
                    d[0] += int(sel.sum()); d[1] += float((1 - s[sel]).sum()); d[2] += float(err[sel].sum())
        tot += float((1 - s[ok]).sum())
N = sum(r['T'] for r in runs)
print(f"total loss units {tot:.1f} over {N} rows x 4 obs  (mean score {1 - tot / N / 4:.4f})")
for o, _ in OBS:
    for (oo, g, t), v in sorted(tab.items()):
        if oo == o and t == 'all':
            late = tab.get((o, g, 'late'), [0, 0.0, 0.0]); w2 = tab.get((o, g, 'W2'), [0, 0.0, 0.0])
            print(f"{o:8s} {g:11s} n {v[0]:5d} loss/row {v[1]/v[0]:.3f} bias {v[2]/v[0]:+6.2f} share {v[1]/tot:.3f} | late n {late[0]:4d} l/r {late[1]/max(late[0],1):.3f} b {late[2]/max(late[0],1):+6.2f} | W2 n {w2[0]:3d} l/r {w2[1]/max(w2[0],1):.3f} b {w2[2]/max(w2[0],1):+6.2f}")

from r4_mimic_regimes import episodes  # noqa: E402
by = {}
for kind, init, sched in episodes():
    c = ctx(sched)
    cnt = by.setdefault(kind, Counter())
    for k in ('a', 'b'):
        cnt.update(regime(c, k))
for kind, cnt in by.items():
    tt = sum(cnt.values())
    print(f"{kind:12s} " + ' '.join(f"{g}:{v/tt:.3f}" for g, v in sorted(cnt.items())))
