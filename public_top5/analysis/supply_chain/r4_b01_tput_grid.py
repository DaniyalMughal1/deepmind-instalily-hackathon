"""R4: local grid for the sc_ship_tput layer (r4_tput_layer.py) on top of the R3 public-max base, next to the earlier
sc_ship_level prototype (in-memory model edits; read-only). Prints system delta over all rows / late rows (t > 1150),
per-observable deltas, per-run system deltas, and the shipments-only gain split by regime (load / post-stop k < 15)."""
import copy
import json
import math
import sys

sys.path.insert(0, 'public_top5/tools')
import numpy as np  # noqa: E402
import localeval as le  # noqa: E402

BASE = 'models/release/top5/R3/supply_chain'
MOD = le.load(BASE)
G = {'np': np, 'math': math, '_LAYERS': MOD._LAYERS}
exec(open('public_top5/analysis/supply_chain/r4_tput_layer.py').read(), G)
exec(open('public_top5/analysis/supply_chain/r4_ship_layer.py').read(), G)
MODEL = json.load(open(BASE + '/model.json'))
runs = le.load_runs('supply_chain')
sig = le.sigmas(runs)
OBS = list(sig)


def preds(model, r):
    with np.errstate(all='ignore'):
        o = MOD.forecast(model, list(r['actions']), dict(r['initial']))
    return {k: np.asarray(o[k], float) for k in OBS}


BP = {r['exp']: preds(MODEL, r) for r in runs}


def regimes(r):
    oq = np.array([a['order_quantity'] for a in r['actions']])
    reg = np.full(r['T'], 'other', dtype=object)
    since = 10 ** 6
    for t in range(r['T']):
        if oq[t] > 0:
            reg[t] = 'load'
            since = -1
        else:
            since = since + 1 if since < 10 ** 6 else since
            if 0 <= since < 15:
                reg[t] = 'post<15'
    return reg


REG = {r['exp']: regimes(r) for r in runs}


def report(lab, layer, kind='sc_ship_tput'):
    m = copy.deepcopy(MODEL)
    m['structure'].insert(len(m['structure']) - 1, dict(layer, kind=kind))
    d_all, d_late, per, dob, dreg = [], [], {}, {o: [] for o in OBS}, {'load': [], 'post<15': []}
    for r in runs:
        pv = preds(m, r)
        pb = BP[r['exp']]
        ok = np.isfinite(r['y']['shipments'])
        dd = {o: 1 / (1 + np.abs(pv[o] - r['y'][o]) / sig[o]) - 1 / (1 + np.abs(pb[o] - r['y'][o]) / sig[o]) for o in OBS}
        ds = np.mean([dd[o] for o in OBS], axis=0)
        d_all.append(ds[ok])
        d_late.append(ds[ok & (r['t'] > 1150)])
        per[r['exp']] = ds[ok].mean()
        for o in OBS:
            dob[o].append(dd[o][ok])
        for k in dreg:
            dreg[k].append(ds[ok & (REG[r['exp']] == k)])
    a, lt = np.concatenate(d_all), np.concatenate(d_late)
    n = len(a)
    print('%-46s all %+.5f late %+.5f | ship %+.4f | load %+.5f post %+.5f (sys-sum/rows) | %s' % (
        lab, a.mean(), lt.mean(), np.concatenate(dob['shipments']).mean(),
        np.concatenate(dreg['load']).sum() / n, np.concatenate(dreg['post<15']).sum() / n,
        ' '.join('%s %+.4f' % kv for kv in per.items())))
    return a.mean()


if __name__ == '__main__':
    report('OLD r4_ship_floor (20/25, J0 3)', dict(F_LO=20.0, F_HI=25.0, R_LO=0.35, R_HI=0.75, J0=3, O_MIN=35.0, R_MIN=0.3, P_MIN=0.45), 'sc_ship_level')
    report('tput default K_R55 K_P32 CAP25 J0 4', {})
    for j0 in (3, 4, 5):
        report('  J0 %d' % j0, dict(J0=j0))
    for cap in (22, 24, 26, 28, 30):
        report('  CAP %d' % cap, dict(F_CAP=cap))
    for kr in (45, 50, 55, 60):
        report('  K_R %d' % kr, dict(K_R=kr))
    for kp in (20, 28, 36, 1000):
        report('  K_P %d' % kp, dict(K_P=kp))
    for om in (20, 35, 50):
        report('  O_MIN %d' % om, dict(O_MIN=om))
    for kpost in (3, 4, 6, 10, 15):
        report('  K_POST %d' % kpost, dict(K_POST=kpost))
