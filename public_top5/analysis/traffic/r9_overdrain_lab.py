"""R8/R9 lab: traffic_over_drain (r9_overdrain_layer.py) on top5/R7: local deltas (all / early / late / W2 / per run) and
public_like exposure per category (row-obs written, mean |delta| / local sigma), plus a pseudo-truth gain on the fast
route (truth := v_empty at drain clock >= 34, flow := 0 at clock >= 24; local support 4/4 events)."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402
import pubsched as PS  # noqa: E402

R7 = 'models/release/top5/R7/traffic'
O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
M = json.load(open(R7 + '/model.json'))
ST = {s['kind']: s for s in M['structure']}
OVG, GATE = ST['traffic_speed_load_ovg'], ST['traffic_empty_gate']
NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r9_overdrain_layer.py').read(), NS)
OD = NS['_LAYERS']['traffic_over_drain']
BASE_ST = {k: OVG[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi')}
BASE_ST.update(enabled=True, v_empty={'a': GATE['v_fresh']['a'], 'b': GATE['v_fresh']['b']}, g_ref=0.5, c_on=21.0,
               c_flow=23.0, tau=3.5, parts=['fast'])
preds = [LE.predict(R7, r) for r in runs]


def evaluate(st, label, obs=O4):
    tot = {'all': [0.0, 0], 'late': [0.0, 0], 'early': [0.0, 0], 'w2': [0.0, 0]}
    per = {}
    wr = 0
    for r, p in zip(runs, preds):
        new = OD(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
        d = np.zeros(r['T'])
        for o in obs:
            s1 = 1 / (1 + np.abs(new[o] - r['y'][o]) / sig[o])
            s0 = 1 / (1 + np.abs(p[o] - r['y'][o]) / sig[o])
            d += np.nan_to_num(s1 - s0)
            wr += int(np.sum(new[o] != p[o]))
        d /= 4.0
        per[r['exp']] = d.mean()
        late = r['t'] > 1150
        for k, m in (('all', np.ones(r['T'], bool)), ('late', late), ('early', ~late)):
            tot[k][0] += d[m].sum(); tot[k][1] += m.sum()
        if r['exp'].startswith('W2'):
            tot['w2'][0] += d.sum(); tot['w2'][1] += r['T']
    res = {k: v[0] / max(v[1], 1) for k, v in tot.items()}
    pr = ' '.join(f"{k.replace('W2-traffic-', 'W2')}:{v:+.4f}" for k, v in per.items() if abs(v) > 1e-6)
    print(f"{label:40s} all {res['all']:+.5f} early {res['early']:+.5f} late {res['late']:+.5f} w2 {res['w2']:+.5f} wr {wr:5d} | {pr}")
    return res


def public(st, label, n_per=8, seed=11, sig_pub=None):
    meta = json.load(open('static/kit_meta.json'))['traffic']
    census = json.load(open('static/census_summary.json'))['traffic']['stats']
    mod = LE.load(R7)
    rng = np.random.default_rng(seed)
    out = {}
    for kind in ('sustained', 'order', 'recovery', 'composition'):
        wr, bite, n = 0, 0.0, 0
        for _ in range(n_per):
            init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in O4}
            acts = PS.public_like(meta, 4000, rng, kind)
            rows = mod.predict(dict(init), list(acts), {})
            base = {o: np.array([rw[o] for rw in rows]) for o in O4}
            new = OD(st, acts, init, {o: base[o].copy() for o in O4})
            for o in O4:
                dd = np.abs(new[o] - base[o])
                wr += int(np.sum(dd > 1e-12)); bite += float(np.sum(np.minimum(dd / sig[o], 1.0)))
            n += 4 * len(acts)
        out[kind] = (wr / n, bite / n)
    s = ' '.join(f"{k[:4]} wr {v[0]:.3f} bite {v[1]:.4f}" for k, v in out.items())
    print(f"   public_like {label:30s} {s} | mean bite {np.mean([v[1] for v in out.values()]):.4f}")
    return out


if __name__ == '__main__':
    evaluate(BASE_ST, 'fast default c_on21 c_fl23 tau3.5')
    evaluate(BASE_ST, 'fast speeds only', obs=('speed_a', 'speed_b'))
    evaluate(BASE_ST, 'fast flows only', obs=('flow_a', 'flow_b'))
    for con in (18, 24, 28, 34, 40):
        evaluate(dict(BASE_ST, c_on=con), f'fast c_on {con}')
    for cf in (20, 26, 30, 40):
        evaluate(dict(BASE_ST, c_flow=cf), f'fast c_flow {cf}')
    for tau in (2.5, 5.0):
        evaluate(dict(BASE_ST, tau=tau), f'fast tau {tau}')
    for cfs in (30, 36, 40, 50):
        evaluate(dict(BASE_ST, parts=['slow'], c_flow_s=cfs), f'slow flow0 c_flow_s {cfs}')
    for ps, cos in ((42.2, 36), (44.3, 36), (46.4, 36), (42.2, 45), (48.9, 36)):
        evaluate(dict(BASE_ST, parts=['slow'], p_s=ps, c_on_s=cos), f'slow plateau {ps} c_on_s {cos}')
    public(BASE_ST, 'fast default')
