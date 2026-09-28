"""R3 base remaining local loss (1 - score) by observable x regime (route-specific regime tags from r4lab.regime),
all rows / late (t > 1150) / W2, plus per-run per-observable scores."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, CTX, regime, score_rows  # noqa: E402

OBS = (('flow_a', 'a'), ('flow_b', 'b'), ('speed_a', 'a'), ('speed_b', 'b'))
tab, tot = {}, 0.0
for r, p, c in zip(runs, preds, CTX):
    for o, k in OBS:
        reg = regime(c, k)
        s = score_rows(p[o], r, o)
        ok = ~np.isnan(s)
        for g in np.unique(reg):
            for tag, sel in (('all', reg == g), ('late', (reg == g) & (r['t'] > 1150)), ('W2', (reg == g) & r['exp'].startswith('W2'))):
                sel = sel & ok
                if sel.sum():
                    d = tab.setdefault((o[:1] + o[-1:] if False else o, g, tag), [0, 0.0])
                    d[0] += int(sel.sum()); d[1] += float((1 - s[sel]).sum())
        tot += float((1 - s[ok]).sum())
print(f"total loss units {tot:.1f} over {sum(r['T'] for r in runs)} rows x 4 obs")
for o, _ in OBS:
    for (oo, g, t), v in sorted(tab.items()):
        if oo == o and t == 'all':
            late = tab.get((o, g, 'late'), [0, 0.0]); w2 = tab.get((o, g, 'W2'), [0, 0.0])
            print(f"{o:8s} {g:11s} n {v[0]:5d} loss/row {v[1]/v[0]:.3f} share {v[1]/tot:.3f} | late n {late[0]:4d} loss/row {late[1]/max(late[0],1):.3f} | W2 n {w2[0]:3d} loss/row {w2[1]/max(w2[0],1):.3f}")
print('per-run score (fa fb va vb; late t>1150 in brackets for E103L)')
for r, p in zip(runs, preds):
    sc = [np.nanmean(score_rows(p[o], r, o)) for o, _ in OBS]
    lt = ''
    if r['T'] > 1150:
        lt = ' late [' + ' '.join(f"{np.nanmean(score_rows(p[o], r, o)[r['t'] > 1150]):.3f}" for o, _ in OBS) + ']'
    print(f"  {r['exp']:14s} " + ' '.join(f"{v:.3f}" for v in sc) + lt)
