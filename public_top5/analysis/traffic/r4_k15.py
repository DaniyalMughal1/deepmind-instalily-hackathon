"""TR-S1 settle-length K=15 (vs deployed 25) on the R3 base: local deltas + test-like bite (speeds only)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import MOD, OVG, evaluate  # noqa: E402

LAY = MOD._LAYERS['traffic_speed_load_ovg']


def kfn(K):
    st = dict(OVG, K=K)

    def fn(r, p, c):
        return LAY(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
    return fn


if __name__ == '__main__':
    OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
    for K in (25, 20, 15, 10):
        evaluate(kfn(K), f'TR-S1 K={K}', obs=OBS4)
    from r4_relax_bite import bite
    bite(kfn(15), 'TR-S1 K=15')
