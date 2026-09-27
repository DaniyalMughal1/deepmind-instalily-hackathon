"""TR-S1 settle-mask variants: overload-recency guard (steps since the last overloaded step >= W)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from speedlab import *  # noqa


def since_true(mask):
    """steps since the last True (inf-like large if never)."""
    n = len(mask)
    out = np.empty(n)
    last = -10**9
    for i in range(n):
        if mask[i]:
            last = i
        out[i] = i - last
    return out


def trs1_ov(W=60, K=25, over_q2max=17.5, a=DEP['a'], b=DEP['b'], w=1.0, per_route=False):
    def fn(r, p, c):
        A = c['A']
        ramp, sg = A[:, C.index('ramp_metering')], A[:, C.index('signal_timing')]
        q2 = c['q2']
        over = (ramp > 1e-9) & ((q2 > DEP['kappa'] * np.minimum(sg, 1 - sg)) | (q2 > over_q2max))
        so = since_true(over)
        base_m = (ramp > 1e-9) & (c['since'] >= K) & (q2 >= 3.0) & (q2 <= 17.5) & (so >= W)
        v = np.clip(a + b * q2, 0, 49.3)
        out = {}
        for o, share in (('speed_a', sg), ('speed_b', 1 - sg)):
            g = share if per_route else np.minimum(sg, 1 - sg)
            m = base_m & (q2 <= 0.9 * DEP['kappa'] * g)
            out[o] = np.where(m, (1 - w) * p[o] + w * v, p[o])
        return out
    return fn


if __name__ == '__main__':
    evaluate(trs1(), 'TR-S1 deploy')
    for W in (30, 45, 60, 80, 100):
        evaluate(trs1_ov(W=W), f'TR-S1 ov W{W}')
    for W in (45, 60):
        evaluate(trs1_ov(W=W, K=15), f'TR-S1 ov W{W} K15')
    evaluate(trs1_ov(W=60, over_q2max=1e9), 'TR-S1 ov W60 (guard-only over)')
    evaluate(trs1_ov(W=60, a=39.84814022981446, b=-0.7273208603044644), 'TR-S1 ov W60 FIT_PRE')
