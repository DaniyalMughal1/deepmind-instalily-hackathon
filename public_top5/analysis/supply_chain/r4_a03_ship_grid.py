"""R4: local grid for the sc_ship_level prototype on top of the R3 base (in-memory model edits; read-only).
Prints system delta (all rows / late t>1150), per-observable and per-run deltas."""
import sys, json, math, copy
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

BASE = 'models/release/top5/R3/supply_chain'
MOD = le.load(BASE)
exec(open('public_top5/analysis/supply_chain/r4_ship_layer.py').read(), {'np': np, 'math': math, '_LAYERS': MOD._LAYERS})
MODEL = json.load(open(BASE + '/model.json'))
runs = le.load_runs('supply_chain'); sig = le.sigmas(runs); OBS = list(sig)


def preds(model, r):
    with np.errstate(all='ignore'):
        o = MOD.forecast(model, list(r['actions']), dict(r['initial']))
    return {k: np.asarray(o[k], float) for k in OBS}


BP = {r['exp']: preds(MODEL, r) for r in runs}


def variant(layer):
    m = copy.deepcopy(MODEL)
    m['structure'].insert(2, dict(layer, kind='sc_ship_level'))
    return m


def report(lab, layer):
    m = variant(layer)
    d_all, d_late, per = [], [], {}
    for r in runs:
        pv = preds(m, r); pb = BP[r['exp']]
        ok = np.isfinite(r['y']['shipments'])
        dd = np.mean([1 / (1 + np.abs(pv[o] - r['y'][o]) / sig[o]) - 1 / (1 + np.abs(pb[o] - r['y'][o]) / sig[o]) for o in OBS], axis=0)
        d_all.append(dd[ok]); d_late.append(dd[ok & (r['t'] > 1150)])
        per[r['exp']] = dd[ok].mean()
    a, l = np.concatenate(d_all), np.concatenate(d_late)
    print('%-44s all %+.5f late %+.5f | %s' % (lab, a.mean(), l.mean() if len(l) else 0, ' '.join('%s %+.4f' % kv for kv in per.items())))
    return a.mean()


if __name__ == '__main__':
    for fh in (20, 24, 26, 28):
        for fl in (14, 17, 20):
            report('load F_LO %d F_HI %d' % (fl, fh), dict(F_LO=fl, F_HI=fh))
    for j0 in (2, 3, 4, 5):
        report('load 17/26 J0 %d' % j0, dict(F_LO=17, F_HI=26, J0=j0))
    for fp in (20, 25, 30, 35):
        for kp in (5, 10, 15, 20):
            report('post only F_POST %d K_POST %d' % (fp, kp), dict(F_LO=0, F_HI=0, F_POST=fp, K_POST=kp))
