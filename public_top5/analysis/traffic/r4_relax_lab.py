"""Evaluate traffic_hold_relax variants on the R3 base (local runs: all / early / late t>1150 / W2 / per run)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, CTX, evaluate, OVG, GATE, sig, score_rows  # noqa: E402

NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r4_relax_layer.py').read(), NS)
RELAX = NS['_LAYERS']['traffic_hold_relax']

BASE_ST = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'a', 'b', 'bounds', 'controls', 'ref', 'q2_min', 'q2_max',
                               'route_guard_frac', 'ov_win', 'ov_q2', 'v_lo', 'v_hi', 'K')}
BASE_ST.update(enabled=True, v_empty={'a': GATE['v_fresh']['a'], 'b': GATE['v_fresh']['b']},
               lag_v=5, tau_v=6, lag_v0=5, tau_r=3.3, lag_f=10, tau_f=2.5, lag_vd=12, tau_vd=3, lag_fd=11, tau_fd=2,
               parts=['speed_load'])


def relax(**kw):
    st = dict(BASE_ST, **kw)

    def fn(r, p, c):
        return RELAX(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
    return fn


OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')

if __name__ == '__main__':
    evaluate(relax(), 'speed_load lag5 tau6', obs=OBS4)
    for lag, tau in ((0, 6), (3, 6), (5, 4), (5, 8), (7, 7), (4, 5), (6, 5)):
        evaluate(relax(lag_v=lag, tau_v=tau, lag_v0=lag), f'speed_load lag{lag} tau{tau}', obs=OBS4)
    evaluate(relax(lag_v=0, tau_v=1e-6, lag_v0=0), 'speed_load K0 (law from s=0)', obs=OBS4)
    evaluate(relax(parts=['flow_load']), 'flow_load lag10 tau2.5', obs=OBS4)
    for lag, tau in ((8, 2.5), (11, 2.5), (10, 1), (10, 4), (0, 1e-6)):
        evaluate(relax(parts=['flow_load'], lag_f=lag, tau_f=tau), f'flow_load lag{lag} tau{tau}', obs=OBS4)
    evaluate(relax(parts=['drain']), 'drain', obs=OBS4)
    evaluate(relax(parts=['speed_load', 'flow_load']), 'speed+flow load', obs=OBS4)
    evaluate(relax(parts=['speed_load', 'flow_load', 'drain']), 'speed+flow+drain', obs=OBS4)
