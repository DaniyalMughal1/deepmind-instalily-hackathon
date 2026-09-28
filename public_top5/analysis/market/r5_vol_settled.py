"""R5 lane: volume residual (truth - R4 base) in settled rows (steps since the last control change >= S) by control
regime and run, at public-like sigma 0.5; plus the gain of a constant shift restricted to settled rows. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/market')
import r5_harness as H  # noqa: E402

rows = []
for r in H.RUNS:
    a, b = H.ctrl(r)
    p = H.BASE_OUT[r['run_id']]['volume']; y = r['y']['volume']; pr = H.BASE_OUT[r['run_id']]['price']; yp = r['y']['price']
    since = np.zeros(r['T'], int)
    for i in range(1, r['T']):
        since[i] = 0 if (a[i] != a[i - 1] or b[i] != b[i - 1]) else since[i - 1] + 1
    for i in range(r['T']):
        if np.isfinite(y[i]):
            rows.append((r['exp'], i + 1, a[i], b[i], since[i], y[i] - p[i], p[i], y[i]))
ex = np.array([x[0] for x in rows]); A = np.array([x[1:] for x in rows], float)
t, a, b, s, e, p, y = A.T
for S in (0, 10, 20, 40, 80):
    m = (s >= S) & (t > 25)
    print(f'since>={S:3d} n={m.sum():5d} mean resid {e[m].mean():+.4f} median {np.median(e[m]):+.4f} truth mean {y[m].mean():.3f} base {p[m].mean():.3f}')
    for ee in np.unique(ex):
        mm = m & (ex == ee)
        if mm.sum():
            print(f'    {ee:6s} n={mm.sum():4d} median resid {np.median(e[mm]):+.4f}  truth {np.median(y[mm]):.3f}')
m = (s >= 20) & (t > 25)
for lab, mk in (('r', (a < .05) & (b < .05)), ('p-ish lam>.6', (a + b) / 2 > .6), ('mid', ((a + b) / 2 > .2) & ((a + b) / 2 <= .6)), ('ir-dom', a - b > .4), ('tax-dom', b - a > .4)):
    mm = m & mk
    if mm.sum():
        print(f'settled {lab:14s} n={mm.sum():4d} median resid {np.median(e[mm]):+.4f} truth {np.median(y[mm]):.3f} base {np.median(p[mm]):.3f}')
