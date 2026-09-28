"""R4 lane: where the R3 depth error sits (sigma 9): per run, per t-window, per control regime; mean signed error
(pred - truth) and score. Also volume (sigma 0.5). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r4_harness as H  # noqa: E402

for o in ('depth', 'volume'):
    print('==', o)
    rows = []
    for r in H.RUNS:
        a, b = H.ctrl(r)
        p = H.BASE_OUT[r['run_id']][o]; y = r['y'][o]
        e = p - y
        since = np.zeros(r['T'], int)
        for i in range(1, r['T']):
            since[i] = 0 if (a[i] != a[i - 1] or b[i] != b[i - 1]) else since[i - 1] + 1
        for i in range(r['T']):
            if np.isfinite(e[i]):
                rows.append((r['exp'], i + 1, a[i], b[i], since[i], e[i]))
    ex = np.array([x[0] for x in rows]); A = np.array([x[1:] for x in rows], float)
    t, a, b, s, e = A.T
    sig = H.SIG[o]
    def show(name, m):
        if m.sum():
            print(f'  {name:28s} n={int(m.sum()):5d} bias={e[m].mean():+.3f} mae={np.abs(e[m]).mean():.3f} score={np.mean(1/(1+np.abs(e[m])/sig)):.3f} loss_share={np.sum(1-1/(1+np.abs(e[m])/sig))/np.sum(1-1/(1+np.abs(e)/sig)):.2f}')
    for lo, hi in ((1, 5), (6, 20), (21, 60), (61, 200), (201, 1300)):
        show(f't {lo}-{hi}', (t >= lo) & (t <= hi))
    for lo, hi in ((0, 5), (6, 20), (21, 60), (61, 2000)):
        show(f'since change {lo}-{hi} (t>20)', (s >= lo) & (s <= hi) & (t > 20))
    show('r', (a == 0) & (b == 0) & (t > 20))
    show('ir-only', (a > 0.5) & (b == 0))
    show('tax-only', (a == 0) & (b > 0.5))
    show('joint', (a > 0) & (b > 0))
