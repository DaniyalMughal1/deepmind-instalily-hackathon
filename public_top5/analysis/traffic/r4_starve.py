"""Route-starved settled holds on the R3 base: exactly one route is over its own green-share capacity
(q/2 > kappa * share_x). Per-route identity flow_x = min(q/2, kappa * share_x): the starved route passes its capacity
(any q), the other route passes its demand q/2 (q/2 <= q2_other_max) and, inside the TR-S1 domain (3 <= q/2 <= 17.5,
q/2 <= 0.9 kappa share_y, own-route overload recency >= 60), gets the TR-S1 speed law. Settled = since >= K.
Local evidence: P1 t101-160 (route a starved, q/2 38.8), W1 D t1261-1320 (route a starved, q/2 12.8)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, CTX, evaluate, OVG, since_true, KAP, sig  # noqa: E402

C6 = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")


def starve(K=25, W=60, cap_frac=1.0, other_max=17.5, speeds=True, flows_starved=True, flows_other=True):
    def fn(r, p, c):
        A = np.array([[float(a[k]) for k in C6] for a in r['actions']])
        sg = np.clip(A[:, 0], .1, .9)
        ramp, toll = np.clip(A[:, 3], 0, 1), np.clip(A[:, 2], 0, 5)
        q2 = ramp * OVG['D0'] * (OVG['D5'] / OVG['D0']) ** (toll / 5) / 2
        n = len(A)
        chg = np.ones(n, bool)
        chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > 1e-9, axis=1)
        idx = np.where(chg, np.arange(n), 0)
        since = np.arange(n) - np.maximum.accumulate(idx)
        on = (ramp > 1e-9) & (since >= K)
        share = {'a': sg, 'b': 1 - sg}
        ov = {x: (ramp > 1e-9) & (q2 > KAP * share[x]) for x in 'ab'}
        out = {o: p[o].copy() for o in p}
        g = np.minimum(sg, 1 - sg)
        over_sh = (ramp > 1e-9) & ((q2 > KAP * g) | (q2 > 17.5))
        shared = on & (q2 >= 3) & (q2 <= 17.5) & (q2 <= .9 * KAP * g) & (since_true(over_sh) >= W)
        for x, y in (('a', 'b'), ('b', 'a')):
            st = on & ov[x] & ~ov[y]          # x starved, y not
            if flows_starved:
                out['flow_' + x] = np.where(st, cap_frac * KAP * share[x], out['flow_' + x])
            if flows_other:
                out['flow_' + y] = np.where(st & (q2 <= other_max), q2, out['flow_' + y])
            if speeds:
                over_y = (ramp > 1e-9) & ((q2 > KAP * share[y]) | (q2 > 17.5))
                my = st & (q2 >= 3) & (q2 <= 17.5) & (q2 <= .9 * KAP * share[y]) & (since_true(over_y) >= W) & ~shared
                out['speed_' + y] = np.where(my, np.clip(OVG['a'] + OVG['b'] * q2, 0, 49.3), out['speed_' + y])
        return out
    return fn


if __name__ == '__main__':
    OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
    evaluate(starve(), 'starve all', obs=OBS4)
    evaluate(starve(speeds=False, flows_other=False), 'starve: starved-route capacity flow', obs=OBS4)
    evaluate(starve(speeds=False, flows_starved=False), 'starve: other-route demand flow', obs=OBS4)
    evaluate(starve(flows_starved=False, flows_other=False), 'starve: other-route speed law', obs=OBS4)
    from r4_relax_bite import bite
    bite(starve(), 'starve all')
    bite(starve(speeds=False, flows_other=False), 'starve: starved-route capacity flow only')
