"""R4: local grid for the sc_sup_hirecv prototype on top of the R3 base (in-memory; read-only). System / late / per-run deltas."""
import sys, json, math, copy
sys.path.insert(0, 'public_top5/tools')
import numpy as np
import localeval as le

BASE = 'models/release/top5/R3/supply_chain'
MOD = le.load(BASE)
exec(open('public_top5/analysis/supply_chain/r4_sup_layer.py').read(), {'np': np, 'math': math, '_LAYERS': MOD._LAYERS})
MODEL = json.load(open(BASE + '/model.json'))
runs = le.load_runs('supply_chain'); sig = le.sigmas(runs); OBS = list(sig)


def preds(model, r):
    with np.errstate(all='ignore'):
        o = MOD.forecast(model, list(r['actions']), dict(r['initial']))
    return {k: np.asarray(o[k], float) for k in OBS}


BP = {r['exp']: preds(MODEL, r) for r in runs}


def report(lab, layer, pos=2):
    m = copy.deepcopy(MODEL)
    m['structure'].insert(pos, dict(layer, kind='sc_sup_hirecv'))
    d_all, d_late, per, dsup = [], [], {}, []
    for r in runs:
        pv = preds(m, r); pb = BP[r['exp']]
        ok = np.isfinite(r['y']['shipments'])
        dd = {o: 1 / (1 + np.abs(pv[o] - r['y'][o]) / sig[o]) - 1 / (1 + np.abs(pb[o] - r['y'][o]) / sig[o]) for o in OBS}
        ds = np.mean([dd[o] for o in OBS], axis=0)
        d_all.append(ds[ok]); d_late.append(ds[ok & (r['t'] > 1150)]); dsup.append(dd['inventory_supplier'][ok])
        per[r['exp']] = ds[ok].mean()
    a, l = np.concatenate(d_all), np.concatenate(d_late)
    print('%-40s all %+.5f (sup %+.4f) late %+.5f | %s' % (lab, a.mean(), np.concatenate(dsup).mean(), l.mean(), ' '.join('%s %+.4f' % kv for kv in per.items())))


if __name__ == '__main__':
    report('default D30 G6 RET 48/48/30', {})
    for d in (20, 25, 35, 45):
        report('D %d' % d, dict(D=d))
    report('no RET', dict(RET=[]))
    report('G 0', dict(G=0.0))
    report('R_SUP 1.0', dict(R_SUP=1.0))
    report('R_SUP 1.4', dict(R_SUP=1.4))
    for h in (2, 3, 4, 5):
        report('H_FULL %d' % h, dict(H_FULL=h))
