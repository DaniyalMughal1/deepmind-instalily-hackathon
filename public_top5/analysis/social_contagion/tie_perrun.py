"""Per-run / per-block deltas of the tie->a refit (fit on runs+W1) vs base."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
from tiefit import *

th, _ = fit(['ta', 'tb', 'tauT'], ['runs', 'w1'], x0=[0.005, TH0['tb'], TH0['tauT']], lo=[1e-6, 1e-6, 5.0], hi=[1.0, 1.0, 1000.0])
print({k: th[k] for k in ('ta', 'tb', 'tauT')})
s = np.array([sig[o] for o in OBS])
for r, U, Y, y0 in DATA:
    P0 = pred(TH0, r, U, y0)
    P1 = pred(th, r, U, y0)
    S0 = 1 / (1 + np.abs(P0 - Y) / s)
    S1 = 1 / (1 + np.abs(P1 - Y) / s)
    print(f"{r['exp']:8s} T={r['T']:5d} d_a {np.nanmean(S1[:,0]-S0[:,0]):+.4f} d_b {np.nanmean(S1[:,1]-S0[:,1]):+.4f}")
    if r['exp'] == 'E103L':
        A = r['actions']
        s0 = 0
        for i in range(1, r['T'] + 1):
            if i == r['T'] or A[i] != A[s0]:
                d = np.nanmean((S1 - S0)[s0:i], axis=0)
                if np.abs(d).max() > 0.004:
                    a = A[s0]
                    print(f"    t{s0+1:5d}-{i:5d} s{a['seeding']:.1f} i{a['incentive']:.1f} b{a['bridge_outreach']:.2f}  d_a {d[0]:+.4f} d_b {d[1]:+.4f}  err_a base {np.nanmean(P0[s0:i,0]-Y[s0:i,0]):+6.1f} new {np.nanmean(P1[s0:i,0]-Y[s0:i,0]):+6.1f}  err_b base {np.nanmean(P0[s0:i,1]-Y[s0:i,1]):+6.1f} new {np.nanmean(P1[s0:i,1]-Y[s0:i,1]):+6.1f}")
                s0 = i
