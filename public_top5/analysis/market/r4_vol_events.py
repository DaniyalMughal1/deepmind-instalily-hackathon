"""R4 lane: volume residual (truth - R3 base) event study around control changes (t > 20), by change type
(load up / load down by the corridor coordinate lam, and interest up/down), mean over events at lags 0..40. Also the
same for the TRUE price speed |dp|/5 vs the base's (to see whether the volume misses follow the price-speed misses)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H  # noqa: E402

LAGS = (0, 2, 4, 6, 8, 10, 15, 20, 30, 40)
ev = {}
for r in H.RUNS:
    a, b = H.ctrl(r)
    lam = (a + b) / 2
    y = r['y']['volume']; p = H.BASE_OUT[r['run_id']]['volume']
    yp = r['y']['price']; pp = H.BASE_OUT[r['run_id']]['price']
    def spd(x):
        x = np.where(np.isnan(x), np.nanmean(x), x)
        xx = np.concatenate([np.full(5, x[0]), x]); return np.abs(xx[5:] - xx[:-5]) / 5
    st, sp = spd(yp), spd(pp)
    for i in range(20, r['T'] - 1):
        if a[i] != a[i - 1] or b[i] != b[i - 1]:
            kind = ('lam_up' if lam[i] > lam[i - 1] + 0.05 else 'lam_down' if lam[i] < lam[i - 1] - 0.05 else 'lam_same') + \
                   ('/ir_up' if a[i] > a[i - 1] + 0.05 else '/ir_down' if a[i] < a[i - 1] - 0.05 else '/ir_same')
            row = [np.nan if i + L >= r['T'] else (y[i + L] - p[i + L]) for L in LAGS]
            row2 = [np.nan if i + L >= r['T'] else (st[i + L] - sp[i + L]) for L in LAGS]
            ev.setdefault(kind, []).append((row, row2))
for k, v in sorted(ev.items()):
    A = np.array([x[0] for x in v], float); B = np.array([x[1] for x in v], float)
    print(f'{k:18s} n={len(v):2d} vol resid ' + ' '.join(f'{m:+.2f}' for m in np.nanmean(A, 0)) + ' | speed resid ' + ' '.join(f'{m:+.2f}' for m in np.nanmean(B, 0)))
print('lags', LAGS)
