"""Per-route guard extension of TR-S1 (+ demand_flow flows) on the R3 base: a route whose OWN share passes the guard
(q/2 <= 0.9 kappa share_X, own-route overload recency >= 60, 3 <= q/2 <= 17.5, since >= K) is written even when the
other route is overloaded. Only rows the shared-guard layers leave unwritten change."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, CTX, evaluate, OVG, since_true, KAP  # noqa: E402


def perroute(K=25, W=60, flows=True, speeds=True, guard=0.9, fguard=1.0):
    def fn(r, p, c):
        A = np.array([[float(a[k]) for k in ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")] for a in r['actions']])
        sg = np.clip(A[:, 0], .1, .9)
        ramp, toll = np.clip(A[:, 3], 0, 1), np.clip(A[:, 2], 0, 5)
        q2 = ramp * OVG['D0'] * (OVG['D5'] / OVG['D0']) ** (toll / 5) / 2
        n = len(A)
        chg = np.ones(n, bool)
        chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > 1e-9, axis=1)
        idx = np.where(chg, np.arange(n), 0)
        since = np.arange(n) - np.maximum.accumulate(idx)
        g = np.minimum(sg, 1 - sg)
        over_sh = (ramp > 1e-9) & ((q2 > KAP * g) | (q2 > 17.5))
        shared = (ramp > 1e-9) & (since >= K) & (q2 >= 3) & (q2 <= 17.5) & (q2 <= .9 * KAP * g) & (since_true(over_sh) >= W)
        out = {o: p[o].copy() for o in p}
        for o, fo, share in (('speed_a', 'flow_a', sg), ('speed_b', 'flow_b', 1 - sg)):
            over_x = (ramp > 1e-9) & ((q2 > KAP * share) | (q2 > 17.5))
            mx = (ramp > 1e-9) & (since >= K) & (q2 >= 3) & (q2 <= 17.5) & (q2 <= guard * KAP * share) & (since_true(over_x) >= W)
            new = mx & ~shared
            if speeds:
                out[o] = np.where(new, np.clip(OVG['a'] + OVG['b'] * q2, 0, 49.3), p[o])
            if flows:
                tdf_sh = (ramp > 1e-9) & (since >= K) & (q2 <= KAP * g)
                mf = (ramp > 1e-9) & (since >= K) & (q2 <= fguard * KAP * share) & ~tdf_sh & (q2 <= 17.5)
                out[fo] = np.where(mf, q2, p[fo])
        return out
    return fn


if __name__ == '__main__':
    OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
    evaluate(perroute(), 'per-route speeds+flows', obs=OBS4)
    evaluate(perroute(flows=False), 'per-route speeds', obs=OBS4)
    evaluate(perroute(speeds=False), 'per-route flows', obs=OBS4)
    from r4_relax_bite import bite
    bite(perroute(), 'per-route speeds+flows')
