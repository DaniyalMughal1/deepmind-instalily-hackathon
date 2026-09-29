"""W1 lab: slow-route (over-capacity route) drain plateau after OVERLOADED loads, as a JSON-only switch of R9's
traffic_over_drain entry (parts ['fast', 'slow'], p_s, c_on_s, c_flow_s).  Local evidence (sg_drain 0.5 events):
E103L t589 42.2, E103L t524 ~46 (censored s45, still rising), P1 t161 46.4, E103L t952 ~48.5 (censored), E101B ~48.5
(sg_drain 0.85).  R9 locally rises far too slowly (P1 s44 38.8 vs 45.9; t952 s44 29.7 vs 47.4) and on public_like
long drains sits on the lo_a floor 42.15.  Scores local deltas at sigma x {1, 0.3, 0.1} and public_like exposure."""
import copy
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402
import pubsched as PS  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R9/traffic'
O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
M = json.load(open(BASE + '/model.json'))
IDX = [i for i, s in enumerate(M['structure']) if s['kind'] == 'traffic_over_drain'][0]
OD0 = M['structure'][IDX]
NS = {'_LAYERS': {}}
exec(open('public_top5/analysis/traffic/r9_overdrain_layer.py').read(), NS)
OD = NS['_LAYERS']['traffic_over_drain']
preds = [LE.predict(BASE, r) for r in runs]


def slow_st(p_s, c_on_s, c_flow_s=36.0, tau=None):
    st = copy.deepcopy(OD0)
    st['parts'] = ['slow']
    st['p_s'] = p_s
    st['c_on_s'] = c_on_s
    st['c_flow_s'] = c_flow_s
    if tau is not None:
        st['tau'] = tau
    return st


def evaluate(st, label, fs=(1.0, 0.3, 0.1)):
    out = []
    for f in fs:
        tot, cnt, per, wr = 0.0, 0, {}, 0
        for r, p in zip(runs, preds):
            new = OD(st, r['actions'], r['initial'], {o: np.asarray(p[o], float) for o in p})
            d = np.zeros(r['T'])
            for o in O4:
                s1 = 1 / (1 + np.abs(new[o] - r['y'][o]) / (f * sig[o]))
                s0 = 1 / (1 + np.abs(p[o] - r['y'][o]) / (f * sig[o]))
                d += np.nan_to_num(s1 - s0)
                wr += int(np.sum(new[o] != p[o]))
            d /= 4.0
            per[r['exp']] = d.mean()
            tot += d.sum(); cnt += r['T']
        out.append((tot / cnt, per, wr))
    pr = ' '.join(f"{k}:{v:+.4f}" for k, v in out[0][1].items() if abs(v) > 1e-6)
    print(f"{label:34s} " + ' '.join(f"s{f}:{o[0]:+.5f}" for f, o in zip(fs, out)) + f" wr {out[0][2]} | {pr}")
    return out


def public(st, label, n_per=8, seed=11):
    meta = json.load(open('static/kit_meta.json'))['traffic']
    census = json.load(open('static/census_summary.json'))['traffic']['stats']
    mod = LE.load(BASE)
    rng = np.random.default_rng(seed)
    res = {}
    for kind in ('sustained', 'order', 'recovery', 'composition'):
        wr, bite, n, mv, nmv = 0, 0.0, 0, 0.0, 0
        for _ in range(n_per):
            init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in O4}
            acts = PS.public_like(meta, 4000, rng, kind)
            rows = mod.predict(dict(init), list(acts), {})
            base = {o: np.array([rw[o] for rw in rows]) for o in O4}
            new = OD(st, acts, init, {o: base[o].copy() for o in O4})
            for o in O4:
                dd = new[o] - base[o]
                m = np.abs(dd) > 1e-12
                wr += int(m.sum()); bite += float(np.sum(np.minimum(np.abs(dd) / sig[o], 1.0)))
                if o == 'speed_a' or o == 'speed_b':
                    mv += float(dd[m].sum()); nmv += int(m.sum())
            n += 4 * len(acts)
        res[kind] = (wr / n, bite / n, mv / max(nmv, 1))
    s = ' '.join(f"{k[:4]} wr {v[0]:.3f} bite {v[1]:.4f} dv {v[2]:+.2f}" for k, v in res.items())
    print(f"   public_like {label:28s} {s} | mean bite {np.mean([v[1] for v in res.values()]):.4f}")
    return res


if __name__ == '__main__':
    print('BASE', BASE)
    evaluate(slow_st(None, 1e9, 36.0), 'slowf only (c_flow_s 36)')
    for cfs in (32.0, 34.0):
        evaluate(slow_st(None, 1e9, cfs), f'slowf only c_flow_s {cfs}')
    for ps in (42.2, 44.0, 45.0, 46.0, 46.4, 47.0, 48.0, 48.9):
        evaluate(slow_st(ps, 32.0), f'p_s {ps} c_on_s 32')
    for con in (28.0, 30.0, 34.0, 36.0):
        evaluate(slow_st(46.4, con), f'p_s 46.4 c_on_s {con}')
    for tau in (3.0, 5.0):
        evaluate(slow_st(46.4, 32.0, tau=tau), f'p_s 46.4 c_on_s 32 tau {tau}')
    public(slow_st(46.4, 32.0), 'p_s 46.4 c_on_s 32')
    public(slow_st(None, 1e9, 36.0), 'slowf only')
