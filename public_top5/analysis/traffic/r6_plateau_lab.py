"""R6 lab: drained-state speed plateau. On gate-drained rows (route drain clock >= N after the last admission, not fresh,
t >= t_report) the R5 base speed is clip(L2 base, lo_k, cap), which sits at the floor lo_a = 42.15 on 70-90% of
test-like drained route-a rows. Variant: speed_k = c_k (constant plateau) on those rows. Local deltas vs R5."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r6lab import evaluate, MOD  # noqa: E402

GATE = [s for s in MOD._MODEL['structure'] if s['kind'] == 'traffic_empty_gate'][0]
EM = None


def masks(actions):
    n = len(actions)
    ramp = np.array([min(max(float(a['ramp_metering']), 0), 1) for a in actions])
    sg = np.array([min(max(float(a['signal_timing']), .1), .9) for a in actions])
    closed = ramp <= 1e-9
    fresh = np.cumprod(closed).astype(bool)
    out = {}
    for k, share in (('a', sg), ('b', 1 - sg)):
        credit = np.minimum(1.0, share / 0.5)
        dr = np.zeros(n, bool)
        clk = 0.0
        for t in range(n):
            clk = clk + credit[t] if closed[t] else 0.0
            dr[t] = closed[t] and clk >= GATE['N']
        out[k] = dr & ~fresh & (np.arange(n) >= GATE['t_report'])
    return out


def plateau(ca, cb):
    def fn(r, p, c):
        m = masks(r['actions'])
        new = {o: np.asarray(p[o], float).copy() for o in p}
        new['speed_a'] = np.where(m['a'], ca, new['speed_a'])
        new['speed_b'] = np.where(m['b'], cb, new['speed_b'])
        return new
    return fn


if __name__ == '__main__':
    O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
    for ca in (42.15, 44, 45, 46, 46.5, 47, 47.5, 48, 48.5, 48.9):
        evaluate(plateau(ca, None if False else 1e9), f'a={ca}', obs=('speed_a',))
    for cb in (46.9, 47.2, 47.5, 48, 48.3, 48.6, 48.9, 49.2):
        evaluate(plateau(1e9, cb), f'b={cb}', obs=('speed_b',))
