"""Bite of speed variants on test-like 4,000-step schedules (src/schedules.category_mimic, 4 categories) and
_runner.schedule. Reports the written fraction of speed-steps, mean |new - base|, and an expected score delta under
'truth = law + empirical residual' (residuals from out-of-sample route segments)."""
import json
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'src')
sys.path.insert(0, 'build')
from speedlab import LE, BASE, LY, DEP, C, SP, trs1  # noqa
from schedules import category_mimic  # noqa
from _runner import schedule  # noqa

meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']
mod = LE.load(BASE)
SIG = {'speed_a': 12.772, 'speed_b': 11.044}


def episodes(n_per=6, seed=7):
    rng = np.random.default_rng(seed)
    out = []
    for kind in ('sustained', 'order', 'recovery', 'composition'):
        for _ in range(n_per):
            init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
            out.append((kind, init, category_mimic(meta, kind, 4000, rng)))
    for _ in range(n_per):
        init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
        out.append(('runner', init, schedule(meta, 4000, rng)))
    return out


EPS = episodes()
BASEP = []
for kind, init, sched in EPS:
    rows = mod.predict(dict(init), list(sched), {})
    BASEP.append({o: np.array([r[o] for r in rows]) for o in meta['observables']})


def bite(fn, label, resid=None):
    resid = np.array(resid if resid is not None else [0.0])
    by = {}
    for (kind, init, sched), p in zip(EPS, BASEP):
        r = {'actions': sched, 'initial': init, 'T': len(sched)}
        A = LY._matrix(DEP, sched)
        m, q2 = LY.qualifying(DEP, A)
        c = {'A': A, 'm': m, 'q2': q2, 'since': LY._since_change(A, 1e-9)}
        new = fn(r, p, c)
        b = by.setdefault(kind, {'n': 0, 'w': 0, 'absd': 0.0, 'gain': 0.0})
        for o in SP:
            w = new[o] != p[o]
            b['n'] += len(w)
            b['w'] += int(w.sum())
            if w.any():
                b['absd'] += float(np.abs(new[o][w] - p[o][w]).sum())
                # expected per-step gain if truth = new + resid (averaged over the residual sample)
                tn = new[o][w][:, None] + resid[None, :]
                g = (1 / (1 + np.abs(new[o][w][:, None] - tn) / SIG[o]) - 1 / (1 + np.abs(p[o][w][:, None] - tn) / SIG[o])).mean(1)
                b['gain'] += float(g.sum())
    tot_n = sum(v['n'] for v in by.values())
    s = f"{label:28s}"
    for k, v in by.items():
        s += f" | {k[:5]} wr {v['w']/v['n']:.3f} |d| {v['absd']/max(v['w'],1):5.2f} sys {v['gain']/v['n']/2:+.4f}"
    allg = sum(v['gain'] for v in by.values()) / tot_n / 2
    allw = sum(v['w'] for v in by.values()) / tot_n
    print(s + f" || ALL wr {allw:.3f} sys-equiv(if truth=law+resid) {allg:+.4f}")


if __name__ == '__main__':
    # out-of-sample residuals truth - law (FIT_DEPLOY) on the W2 + W1 + E102B + E103L aprbs route segments (means)
    RES = [32.3-29.9, 30.0-29.9, 32.4-29.9, 29.8-29.9, 32.3-29.9, 29.9-29.9, 32.1-35.4, 37.8-35.4, 37.1-37.0, 38.5-37.0,
           34.9-32.3, 33.4-32.3, 31.6-32.2, 31.0-32.2, 34.9-35.6, 36.4-35.6, 29.0-32.9, 32.3-32.9]
    print('resid mean %.2f sd %.2f mae %.2f' % (np.mean(RES), np.std(RES), np.mean(np.abs(RES))))
    t0 = time.time()
    bite(trs1(), 'TR-S1 deploy', RES)
    bite(trs1(q2max=13.0), 'TR-S1 q2max13', RES)
    bite(trs1(per_route=True), 'TR-S1 per-route', RES)
    bite(trs1(K=15), 'TR-S1 K15', RES)
