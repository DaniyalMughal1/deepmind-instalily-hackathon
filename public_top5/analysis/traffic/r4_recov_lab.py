"""Round-4 traffic lab for traffic_recovery_cycle (r4_recov_layer.py) on the R3 base: parameter set RECOV (templates
from P1 t101-160), local evaluation (all / early / late / W2 / per run, and per recovery event), and helpers."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, CTX, evaluate, OVG, GATE, sig, score_rows  # noqa: E402

NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r4_recov_layer.py').read(), NS)
LAYER = NS['_LAYERS']['traffic_recovery_cycle']
P1 = [r for r in runs if r['exp'] == 'P1'][0]
T_A = [round(float(v), 2) for v in P1['y']['speed_a'][100:160]]
T_B = [round(float(v), 2) for v in P1['y']['speed_b'][100:160]]
R_ACT = {"clearance_effort": 1.0, "freight_priority": 0.5, "lane_closure": 0.0, "ramp_metering": 0.0, "signal_timing": 0.5, "toll": 5.0}
P_ACT = {"clearance_effort": 0.0, "freight_priority": 1.0, "lane_closure": 0.65, "ramp_metering": 1.0, "signal_timing": 0.15, "toll": 0.0}
RECOV = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'v_lo', 'v_hi')}
RECOV.update(kind='traffic_recovery_cycle', enabled=True, r=R_ACT, p=P_ACT, box_frac=0.65, r_frac=0.1, n_clean=40, n_clean_other=150,
             clean_pad=5, v_free=48.9, law_a=OVG['a'], law_b=OVG['b'], q2_full=38.834, k_min=0.5, T_a=T_A, T_b=T_B,
             s_pulse=150, tau_r=3.5, lag_a=11, lag_b=14, phi_a=1.0, f_pb=4.0,
             d0_a=12.0, dmax_a=33.0, tau_a=19.0, e_a=1.0, d0_b=12.0, dmax_b=23.5, tau_b=8.0, e_b=0.0,
             v_ca=15.0, v_cb=20.0, tau_h_a=8.0, tau_h_b=3.0, plat_a=44.5, plat_b=48.9, w_pre_a=16.0, w_pre_b=7.0,
             f_pre=0.3, f_jump=0.5, tau_up=4.5, f_d_a=16.5, f_d_b=14.8, w_post_a=20, w_post_b=20)
OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')


def recov(**kw):
    st = dict(RECOV, **kw)

    def fn(r, p, c):
        return LAYER(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
    return fn


def event_table(fn, label):
    tot = {o: [0.0, 0.0, 0] for o in OBS4}
    for r, p, c in zip(runs, preds, CTX):
        new = fn(r, p, c)
        for o in OBS4:
            w = (new[o] != p[o]) & ~np.isnan(r['y'][o])
            tot[o][0] += float((1 - score_rows(p[o], r, o))[w].sum())
            tot[o][1] += float((1 - score_rows(new[o], r, o))[w].sum())
            tot[o][2] += int(w.sum())
    print(f"{label:30s} written-row loss base->new: " + ' '.join(f"{o} {v[0]/max(v[2],1):.3f}->{v[1]/max(v[2],1):.3f} (n{v[2]})" for o, v in tot.items()))


if __name__ == '__main__':
    fn = recov()
    evaluate(fn, 'recov default', obs=OBS4)
    event_table(fn, 'recov default')
    for o in OBS4:
        pass
    for kw in ({'lag_b': 16}, {'lag_b': 12}, {'f_pb': 0.0}, {'f_pb': 8.0}, {'phi_a': 0.9}, {'k_min': 0.3},
               {'plat_a': 43.0}, {'plat_a': 46.0}, {'f_d_a': 18.0}, {'f_d_b': 13.0}, {'w_post_a': 40, 'w_post_b': 40},
               {'tau_a': 14.0}, {'tau_a': 25.0}, {'dmax_a': 31.0}, {'dmax_a': 35.0}, {'e_a': 2.0}, {'box_frac': 0.9}):
        evaluate(recov(**kw), 'recov ' + json.dumps(kw), obs=OBS4)
