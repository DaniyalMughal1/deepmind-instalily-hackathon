"""Speed-candidate lab for traffic: base = top5/R2 (st7 V0). Scores speed-only variants per run, late rows, W2.

Variants are functions (run, base_pred, ctx) -> {speed_a, speed_b}. System-equivalent delta = (d_speed_a + d_speed_b) / 4.
"""
import importlib.util
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE

BASE = 'models/release/top5/R2/traffic'
SH = '<shadow-lab>/structure/r6/sat/traffic_speed_load/layer.py'
spec = importlib.util.spec_from_file_location('trs1_layer', SH)
LY = importlib.util.module_from_spec(spec)
spec.loader.exec_module(LY)
import json
DEP = json.load(open('<shadow-lab>/structure/r6/sat/traffic_speed_load/deploy_params.json'))
C = list(LY.CONTROLS)
SP = ('speed_a', 'speed_b')

runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
preds = [LE.predict(BASE, r) for r in runs]


def ctx(r):
    A = LY._matrix(DEP, r['actions'])
    m, q2 = LY.qualifying(DEP, A)
    return {'A': A, 'm': m, 'q2': q2, 'since': LY._since_change(A, 1e-9)}


CTX = [ctx(r) for r in runs]


def score_rows(p, r, o):
    return 1.0 / (1.0 + np.abs(p - r['y'][o]) / sig[o])


def evaluate(fn, label, verbose=True):
    """Returns dict of deltas (system-equivalent, i.e. speed delta sum / 4 over all rows of the group)."""
    groups = {'all': [], 'late': [], 'w2': [], 'nonE103L': []}
    per_run = {}
    tot_n = 0
    dsum = {'all': 0.0, 'late': 0.0, 'w2': 0.0}
    dn = {'all': 0, 'late': 0, 'w2': 0}
    written = 0
    for r, p, c in zip(runs, preds, CTX):
        new = fn(r, p, c)
        d = np.zeros(r['T'])
        for o in SP:
            d += (score_rows(new[o], r, o) - score_rows(p[o], r, o))
            written += int(np.sum(new[o] != p[o]))
        d = np.nan_to_num(d) / 4.0          # system-equivalent per row (4 observables)
        per_run[r['exp']] = (float(d.mean()), int(r['T']))
        dsum['all'] += d.sum(); dn['all'] += r['T']
        late = r['t'] > 1150
        dsum['late'] += d[late].sum(); dn['late'] += late.sum()
        if r['exp'].startswith('W2'):
            dsum['w2'] += d.sum(); dn['w2'] += r['T']
    res = {k: dsum[k] / max(dn[k], 1) for k in dsum}
    res['per_run'] = per_run
    res['written'] = written
    if verbose:
        pr = ' '.join(f"{k.replace('W2-traffic-','W2')}:{v[0]:+.4f}" for k, v in per_run.items())
        print(f"{label:34s} all {res['all']:+.5f} late {res['late']:+.5f} w2 {res['w2']:+.5f} wr {written:5d} | {pr}")
    return res


def base_fn(r, p, c):
    return {o: p[o] for o in SP}


def trs1(a=DEP['a'], b=DEP['b'], q2min=3.0, q2max=17.5, guard=0.9, per_route=False, K=25, w=1.0):
    def fn(r, p, c):
        A = c['A']
        ramp, toll, sg = A[:, C.index('ramp_metering')], A[:, C.index('toll')], A[:, C.index('signal_timing')]
        q2 = c['q2']
        base_m = (ramp > 1e-9) & (c['since'] >= K) & (q2 >= q2min) & (q2 <= q2max)
        v = np.clip(a + b * q2, 0, 49.3)
        out = {}
        for o, share in (('speed_a', sg), ('speed_b', 1 - sg)):
            g = share if per_route else np.minimum(sg, 1 - sg)
            m = base_m & (q2 <= guard * DEP['kappa'] * g)
            out[o] = np.where(m, (1 - w) * p[o] + w * v, p[o])
        return out
    return fn


if __name__ == '__main__':
    print('sigma', {k: round(v, 3) for k, v in sig.items()})
    evaluate(base_fn, 'base')
    evaluate(trs1(), 'TR-S1 deploy (FIT_DEPLOY)')
    evaluate(trs1(a=39.84814022981446, b=-0.7273208603044644), 'TR-S1 FIT_PRE')
    evaluate(trs1(a=39.04833560801663, b=-0.5050871371974668), 'TR-S1 FIT_G1')
    evaluate(trs1(q2max=13.0), 'TR-S1 q2max13')
    evaluate(trs1(per_route=True), 'TR-S1 per-route guard')
    evaluate(trs1(K=15), 'TR-S1 K15')
    evaluate(trs1(K=12), 'TR-S1 K12')
    evaluate(trs1(w=0.5), 'TR-S1 w0.5')
    evaluate(trs1(guard=1.0), 'TR-S1 guard1.0')
