"""dg<0.4 saturated-level law (W2 verdict H_cap, form A) as a post-processor of st4 outputs, for local fitting.

L(dg) piecewise linear through (0.10, L1), (0.25, L2), (0.40, L3); inactive (identity) at dg >= 0.4.
Z = relaxed cap: entry Z = max(q_b, L); then Z += (L - Z)/tau (tau_dn when L < Z, tau_up when L > Z).
queue = min(q_b, Z); wait = w_b * (queue - FL)/(q_b - FL) (Little ratio, only where queue changed)."""
import numpy as np

FL = 22.66386785888851


def apply(q_b, w_b, dg, L1=158.6, L2=207.25, L3=315.0, tau_dn=20.0, tau_up=48.0, wait=True, x0=0.4):
    n = len(q_b)
    q = np.array(q_b, float).copy()
    w = np.array(w_b, float).copy()
    Z = np.inf
    for t in range(n):
        d = dg[t]
        if d >= x0:
            Z = np.inf
            continue
        L = float(np.interp(d, [0.1, 0.25, x0], [L1, L2, L3]))
        if not np.isfinite(Z):
            Z = max(q_b[t], L)
        Z = Z + (L - Z) / (tau_dn if L < Z else tau_up)
        if q_b[t] > Z:
            q[t] = Z
            if wait and q_b[t] > FL + 1e-9:
                w[t] = w_b[t] * max(Z - FL, 0.0) / (q_b[t] - FL)
    return q, w
