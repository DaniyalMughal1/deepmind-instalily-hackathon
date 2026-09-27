"""Probe: bounded interest-only sell-off deficit. z = clip((ir/0.1 - tax/0.05 - 0.5)/0.5, 0, 1);
S_t = min(cap, S_{t-1} (1 - 1/tau_out) + r_in z_t); D = EMA_{tau_s}(S); price -= D (after the base chain).
Per-run price score change (t > 10, sigma 6.5) and per-segment view. Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = 'models/release/top5/R1/market'
runs = L.load_runs('market'); SIG = 6.5
P = {r['run_id']: L.predict(BASE, r)['price'] for r in runs}
def deficit(r, r_in, tau_out, cap, tau_s):
    a = np.array([x['interest_rate'] for x in r['actions']]) / .1; b = np.array([x['transaction_tax'] for x in r['actions']]) / .05
    z = np.clip((a - b - 0.5) / 0.5, 0, 1)
    S, D, s, d = np.empty(len(z)), np.empty(len(z)), 0.0, 0.0
    for i, v in enumerate(z):
        s = min(cap, s * (1 - 1 / tau_out) + r_in * v); d += (s - d) / tau_s; D[i] = d
    return D
def sc(p, r, m): return float(np.mean(1 / (1 + np.abs(p - r['y']['price'])[m] / SIG)))
res = []
for r_in in (0.3, 0.5, 0.7):
    for tau_out in (100, 200, 400):
        for cap in (10.0, 15.0):
            for tau_s in (5.0, 10.0):
                row = [sc(P[r['run_id']] - deficit(r, r_in, tau_out, cap, tau_s), r, r['t'] > 10) - sc(P[r['run_id']], r, r['t'] > 10) for r in runs]
                res.append((np.mean(row), min(row), r_in, tau_out, cap, tau_s, row))
res.sort(key=lambda x: -x[0])
for m, mn, *prm, row in res[:12]:
    print('r_in %.1f tau_out %3d cap %4.1f tau_s %4.1f' % tuple(prm), ' '.join(f'{r["exp"]}:{v:+.4f}' for r, v in zip(runs, row)), ' mean %+.4f min %+.4f' % (m, mn))
