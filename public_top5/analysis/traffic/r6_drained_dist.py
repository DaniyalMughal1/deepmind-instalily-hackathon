"""Distribution of the R5 base drained-state speed predictions on test-like 4,000-step schedules (category_mimic x4,
equal weights as in the public phase: 10 sustained / 10 order / 10 recovery / 10 joint) and on local drained rows."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r6lab import MOD, ctx, regime, runs, preds, CTX  # noqa: E402
from r4_mimic_regimes import episodes  # noqa: E402

GATE = [s for s in MOD._MODEL['structure'] if s['kind'] == 'traffic_empty_gate'][0]
for kind_sel in ('sustained', 'order', 'recovery', 'composition', 'runner'):
    vals = {'a': [], 'b': []}
    for kind, init, sched in episodes(n_per=10, seed=11):
        if kind != kind_sel:
            continue
        rows = MOD.predict(dict(init), list(sched), {})
        c = ctx(sched)
        for k in ('a', 'b'):
            reg = regime(c, k)
            v = np.array([r['speed_' + k] for r in rows])
            vals[k].append(v[reg == 'drained'])
    for k in ('a', 'b'):
        v = np.concatenate(vals[k]) if vals[k] else np.zeros(0)
        if len(v):
            q = np.quantile(v, [0.05, 0.25, 0.5, 0.75, 0.95])
            print(f"{kind_sel:12s} {k} n {len(v):6d} at_lo {np.mean(v <= GATE['lo'][k] + 1e-6):.3f} at_cap {np.mean(v >= GATE['cap'] - 1e-6):.3f} q {np.round(q, 2)}")
print('local drained rows: truth vs pred')
for r, p, c in zip(runs, preds, CTX):
    for k in ('a', 'b'):
        reg = regime(c, k)
        sel = reg == 'drained'
        if sel.sum():
            y = r['y']['speed_' + k][sel]
            print(f"  {r['exp']:8s} {k} n {sel.sum():4d} truth mean {np.nanmean(y):5.2f} med {np.nanmedian(y):5.2f} pred mean {p['speed_' + k][sel].mean():5.2f}")
