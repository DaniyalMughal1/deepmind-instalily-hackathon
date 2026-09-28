"""R7 lab: traffic_over_lag on top of A (r6_relax_sfd) and alone on R5: local deltas + which holds it writes."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
import r6lab  # noqa: E402
from r6lab import runs, evaluate, LE, MOD  # noqa: E402

NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r7_overlag_layer.py').read(), NS)
OL = NS['_LAYERS']['traffic_over_lag']
ST = {s['kind']: s for s in MOD._MODEL['structure']}
OVG = ST['traffic_speed_load_ovg']
BASE_ST = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi')}
BASE_ST.update(enabled=True, K=25, lag_flow=6, tau_flow=4.0, lag_speed=3, tau_speed=15.0, parts=['flow', 'speed'])
O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')


def ol(**kw):
    st = dict(BASE_ST, **kw)

    def fn(r, p, c):
        return OL(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
    return fn


if __name__ == '__main__':
    for base in ('models/release/top5/cand6/traffic/r6_relax_sfd', 'models/release/top5/R5/traffic'):
        r6lab.preds = [LE.predict(base, r) for r in runs]
        evaluate.__globals__['preds'] = r6lab.preds
        print('## base', base)
        evaluate(ol(), 'default f(6,4) v(3,15)', obs=O4)
        evaluate(ol(parts=['flow']), 'flow only', obs=O4)
        evaluate(ol(parts=['speed']), 'speed only', obs=O4)
        for lf, tf in ((0, 4), (3, 4), (6, 2), (6, 8), (10, 4)):
            evaluate(ol(parts=['flow'], lag_flow=lf, tau_flow=tf), f'flow lag{lf} tau{tf}', obs=O4)
        for lv, tv in ((0, 15), (3, 8), (3, 25), (6, 15), (0, 30)):
            evaluate(ol(parts=['speed'], lag_speed=lv, tau_speed=tv), f'speed lag{lv} tau{tv}', obs=O4)
        for K in (15, 40, 60):
            evaluate(ol(K=K), f'default K{K}', obs=O4)
