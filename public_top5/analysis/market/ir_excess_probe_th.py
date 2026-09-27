"""Probe (not a candidate): thresholded interest-excess deficit, D = -K * EMA_tau(clip((a - b - TH)/(1 - TH), 0)). Read-only.
added after the base chain. Per-run price score change (t > 10, sigma 6.5). Read-only."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools'); import localeval as L
BASE = 'models/release/top5/R1/market'
runs = L.load_runs('market'); SIG = 6.5
P = {r['run_id']: L.predict(BASE, r)['price'] for r in runs}
def ema(x, tau):
    out, d = np.empty(len(x)), 0.0
    for i, v in enumerate(x):
        d += (v - d) / tau; out[i] = d
    return out
def sc(p, r, m): return float(np.mean(1 / (1 + np.abs(p - r['y']['price'])[m] / SIG)))
TH = float(sys.argv[1])
for tau in (30, 60, 100, 200):
    for K in (5, 10, 20, 40):
        row = []
        for r in runs:
            a = np.array([x['interest_rate'] for x in r['actions']]) / .1; b = np.array([x['transaction_tax'] for x in r['actions']]) / .05
            S = ema(np.clip((a - b - TH) / (1 - TH), 0, None), tau); p = P[r['run_id']]; m = r['t'] > 10
            row.append(sc(p - K * S, r, m) - sc(p, r, m))
        print(f'tau {tau:3d} K {K:2d}', ' '.join(f'{r["exp"]}:{v:+.4f}' for r, v in zip(runs, row)), ' mean %+.4f' % np.mean(row))
