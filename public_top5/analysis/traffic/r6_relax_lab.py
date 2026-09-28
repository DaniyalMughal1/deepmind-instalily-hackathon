"""R6/R7 lab: R4's traffic_hold_relax (transit-lag relaxation, never submitted) re-evaluated on the R5 base and on the
K=15 follow-up. Deltas are vs R5 (all / early / late t>1150 / W2 / per run); 'on K15' rows subtract the K15 delta."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
import r6lab  # noqa: E402
from r6lab import runs, evaluate, LE, MOD  # noqa: E402

NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r4_relax_layer.py').read(), NS)
RELAX = NS['_LAYERS']['traffic_hold_relax']
ST = {s['kind']: s for s in MOD._MODEL['structure']}
OVG, GATE = ST['traffic_speed_load_ovg'], ST['traffic_empty_gate']
BASE_ST = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'a', 'b', 'bounds', 'controls', 'ref', 'q2_min', 'q2_max',
                               'route_guard_frac', 'ov_win', 'ov_q2', 'v_lo', 'v_hi', 'K')}
BASE_ST.update(enabled=True, v_empty={'a': GATE['v_fresh']['a'], 'b': GATE['v_fresh']['b']},
               lag_v=5, tau_v=6.0, lag_v0=5, tau_r=3.3, lag_f=10, tau_f=1.0, lag_vd=12, tau_vd=3.0, lag_fd=11, tau_fd=2.0,
               parts=['speed_load', 'flow_load', 'drain'])
K15 = 'models/release/top5/cand5/traffic/r6_k15_onA'
PK15 = [LE.predict(K15, r) for r in runs]
IDX = {r['run_id']: i for i, r in enumerate(runs)}
O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')


def relax(on=None, **kw):
    st = dict(BASE_ST, **kw)

    def fn(r, p, c):
        base = PK15[IDX[r['run_id']]] if on == 'k15' else p
        return RELAX(st, r['actions'], r['initial'], {o: np.asarray(base[o], float) for o in base})
    return fn


def k15(r, p, c):
    return PK15[IDX[r['run_id']]]


if __name__ == '__main__':
    a = evaluate(k15, 'K15 (A candidate) vs R5', obs=O4)
    for parts in (['speed_load'], ['flow_load'], ['drain'], ['speed_load', 'flow_load'], ['speed_load', 'flow_load', 'drain']):
        evaluate(relax(parts=parts), 'R5+relax ' + '+'.join(parts), obs=O4)
    for parts in (['speed_load', 'flow_load'], ['speed_load', 'flow_load', 'drain']):
        for K in (15, 25):
            b = evaluate(relax(on='k15', parts=parts, K=K), f'K15+relax(K{K}) ' + '+'.join(parts) + ' [vs R5]', obs=O4)
            print(f"   -> on-A increment: all {b['all'] - a['all']:+.5f} late {b['late'] - a['late']:+.5f} w2 {b['w2'] - a['w2']:+.5f}")
