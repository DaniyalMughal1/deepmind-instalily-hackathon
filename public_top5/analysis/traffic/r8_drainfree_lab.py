"""R8 lab: traffic_drain_free (r8_drainfree_layer.py) on A = cand6/r6_relax_sfd and alone on top5/R6: local deltas
(all / early / late t > 1150 / W2 / per run) and which drain runs it writes."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
import r6lab  # noqa: E402
from r6lab import runs, evaluate, LE, MOD  # noqa: E402

NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r8_drainfree_layer.py').read(), NS)
DF = NS['_LAYERS']['traffic_drain_free']
ST = {s['kind']: s for s in MOD._MODEL['structure']}
OVG, GATE = ST['traffic_speed_load_ovg'], ST['traffic_empty_gate']
BASE_ST = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi', 'q2_min', 'q2_max',
                               'route_guard_frac', 'ov_win')}
BASE_ST.update(enabled=True, v_empty={'a': GATE['v_fresh']['a'], 'b': GATE['v_fresh']['b']}, lag_vd=12, tau_vd=3.0,
               lag_fd=11, tau_fd=2.0, skip_q=True, min_so=0)
O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')


def df(**kw):
    st = dict(BASE_ST, **kw)

    def fn(r, p, c):
        return DF(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
    return fn


if __name__ == '__main__':
    for base in ('models/release/top5/cand6/traffic/r6_relax_sfd', 'models/release/top5/R6/traffic'):
        r6lab.preds = [LE.predict(base, r) for r in runs]
        evaluate.__globals__['preds'] = r6lab.preds
        print('## base', base)
        evaluate(df(), 'default skip_q', obs=O4)
        evaluate(df(skip_q=False), 'incl Q triggers', obs=O4)
        for ms in (10, 30, 60):
            evaluate(df(min_so=ms), f'min_so {ms}', obs=O4)
        for lv, tv in ((6, 3), (9, 3), (12, 6), (15, 3)):
            evaluate(df(lag_vd=lv, tau_vd=tv), f'lag_vd {lv} tau {tv}', obs=O4)
        evaluate(df(), 'speeds only', obs=('speed_a', 'speed_b'))
        evaluate(df(), 'flows only', obs=('flow_a', 'flow_b'))
