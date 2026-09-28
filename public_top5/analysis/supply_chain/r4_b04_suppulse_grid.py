"""R4: local grid and test-like bite for the sc_sup_pulse layer (r4_suppulse_layer.py) on the R3 public-max base (in-memory
model edits; read-only). Local: system delta all rows / late rows, supplier delta, per-run. Test-like (20 episodes of
build/_runner.schedule, census initials): fraction of supplier rows changed and mean base -> variant on changed rows."""
import copy
import json
import math
import sys

sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'build')
import numpy as np  # noqa: E402
import localeval as le  # noqa: E402
from _runner import schedule  # noqa: E402

BASE = 'models/release/top5/R3/supply_chain'
MOD = le.load(BASE)
exec(open('public_top5/analysis/supply_chain/r4_suppulse_layer.py').read(), {'np': np, 'math': math, '_LAYERS': MOD._LAYERS})
MODEL = json.load(open(BASE + '/model.json'))
CAP = MODEL['structure'][0]['cap']
runs = le.load_runs('supply_chain')
sig = le.sigmas(runs)
OBS = list(sig)
meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
rng = np.random.default_rng(20260928)
TL = []
for _ in range(20):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in OBS}
    TL.append((init, schedule(meta, 4000, rng)))


def fc(model, acts, init):
    with np.errstate(all='ignore'):
        o = MOD.forecast(model, list(acts), dict(init))
    return {k: np.asarray(o[k], float) for k in OBS}


BP = {r['exp']: fc(MODEL, r['actions'], r['initial']) for r in runs}
BT = [fc(MODEL, s, i)['inventory_supplier'] for i, s in TL]


def report(lab, layer):
    m = copy.deepcopy(MODEL)
    m['structure'].insert(len(m['structure']) - 1, dict(dict(cap=CAP), **layer, kind='sc_sup_pulse'))
    d_all, d_late, per, dsup = [], [], {}, []
    for r in runs:
        pv = fc(m, r['actions'], r['initial'])
        pb = BP[r['exp']]
        ok = np.isfinite(r['y']['shipments'])
        dd = {o: 1 / (1 + np.abs(pv[o] - r['y'][o]) / sig[o]) - 1 / (1 + np.abs(pb[o] - r['y'][o]) / sig[o]) for o in OBS}
        ds = np.mean([dd[o] for o in OBS], axis=0)
        d_all.append(ds[ok]); d_late.append(ds[ok & (r['t'] > 1150)]); dsup.append(dd['inventory_supplier'][ok])
        per[r['exp']] = ds[ok].mean()
    ch, nb, nv = 0, [], []
    for (i, s), b in zip(TL, BT):
        v = fc(m, s, i)['inventory_supplier']
        c = v != b
        ch += c.sum(); nb.append(b[c]); nv.append(v[c])
    nb, nv = np.concatenate(nb), np.concatenate(nv)
    a, lt = np.concatenate(d_all), np.concatenate(d_late)
    print('%-34s all %+.5f late %+.5f sup %+.4f | testlike changed %.4f base %.0f -> %.0f | %s' % (
        lab, a.mean(), lt.mean(), np.concatenate(dsup).mean(), ch / (20 * 4000), nb.mean() if len(nb) else 0,
        nv.mean() if len(nv) else 0, ' '.join('%s %+.4f' % kv for kv in per.items())))


if __name__ == '__main__':
    report('R_P .6 TOL 5 J_H 20', dict(R_P=0.6, FULL_TOL=5.0, J_H=20))
    for tol in (10, 15, 25, 40):
        report('  TOL %d' % tol, dict(R_P=0.6, FULL_TOL=tol, J_H=20))
    for rp in (0.5, 0.75):
        report('  R_P %.2f' % rp, dict(R_P=rp, FULL_TOL=15.0, J_H=20))
    for jh in (12, 16, 25, 30):
        report('  J_H %d (TOL 15)' % jh, dict(R_P=0.6, FULL_TOL=15.0, J_H=jh))
