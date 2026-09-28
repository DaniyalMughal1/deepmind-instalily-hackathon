"""Light-load extension of the TR-S1 speed law below q/2 = 3 (settled holds, shared guard, overload recency) and
scenario numbers for it and for the per-route (no capacity) subset of the starve candidate."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import OVG, KAP, since_true, evaluate  # noqa: E402
from r4_scen import scen, HYPS  # noqa: E402
from r4_starve import starve, C6  # noqa: E402


def light(lo=1.0, K=25, W=60):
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
        g = np.minimum(sg, 1 - sg)
        over = (ramp > 1e-9) & ((q2 > KAP * g) | (q2 > 17.5))
        m = (ramp > 1e-9) & (since >= K) & (q2 >= lo) & (q2 < 3.0) & (q2 <= .9 * KAP * g) & (since_true(over) >= W)
        v = np.clip(OVG['a'] + OVG['b'] * q2, 0, 49.3)
        return {o: (np.where(m, v, p[o]) if o.startswith('speed') else p[o]) for o in p}
    return fn


if __name__ == '__main__':
    H = {k: HYPS[k] for k in ('truth=new', 'truth=new+/-3 (speed) +/-2 (flow)', 'truth=midpoint(new,base)', 'truth=base')}
    H['truth=48.9 (empty-like)'] = lambda o, n, b: np.full(len(n), 48.9)
    H['truth=new+4'] = lambda o, n, b: n + 4
    scen(light(1.0), 'light [1,3)', H)
    scen(light(1e-9), 'light (0,3)', H)
    scen(starve(flows_starved=False), 'per-route (no cap)', {k: HYPS[k] for k in HYPS})
