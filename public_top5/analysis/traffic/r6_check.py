"""R6/R7 traffic candidate checks through the real folders: local deltas (all / early / late / W2 / per run) vs each
candidate's own base; test-like exposure per public category (category_mimic sustained / order / recovery / composition,
10 episodes each, equal weights = the public phase mix) + _runner.schedule: % rows changed per observable, mean |delta|;
runtime per 4,000-step episode; forbidden-token scan; folder shas."""
import json
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'src')
sys.path.insert(0, 'build')
import r6lab  # noqa: E402
from r6lab import runs, LE  # noqa: E402
from mkvariant import folder_sha  # noqa: E402
from schedules import category_mimic  # noqa: E402
from _runner import schedule  # noqa: E402
from pathlib import Path  # noqa: E402

O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
R5 = 'models/release/top5/R5/traffic'
C6 = 'models/release/top5/cand6/traffic/'
K15 = 'models/release/top5/cand5/traffic/r6_k15_onA'
PAIRS = [(R5, K15), (R5, C6 + 'r6_relax_sf'), (R5, C6 + 'r6_relax_sfd'), (C6 + 'r6_relax_sf', C6 + 'r7_k15_onA'),
         (C6 + 'r6_relax_sf', C6 + 'r6_relax_sfd'), (R5, C6 + 'r7_drain_alone'), (R5, C6 + 'r7_k15_alone')]
BAD = ['print(', 'pickle.', 'sklearn', 'joblib', 'subprocess', 'np.NaN', 'np.float_']
meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']


def eps(n_per=10, seed=2026):
    rng = np.random.default_rng(seed)
    out = []
    for kind in ('sustained', 'order', 'recovery', 'composition', 'runner'):
        for _ in range(n_per):
            init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
            sched = schedule(meta, 4000, rng) if kind == 'runner' else category_mimic(meta, kind, 4000, rng)
            out.append((kind, init, sched))
    return out


EPS = eps()


def via(folder):
    def fn(r, p, c):
        return LE.predict(folder, r)
    return fn


def exposure(base, var):
    mb, mv = LE.load(base), LE.load(var)
    by = {}
    for kind, init, sched in EPS:
        rb = mb.predict(dict(init), list(sched), {})
        rv = mv.predict(dict(init), list(sched), {})
        d = by.setdefault(kind, {o: [0, 0.0] for o in O4})
        d['n'] = d.get('n', 0) + len(sched)
        d['any'] = d.get('any', 0)
        anyc = np.zeros(len(sched), bool)
        for o in O4:
            yb = np.array([x[o] for x in rb]); yv = np.array([x[o] for x in rv])
            ch = yv != yb
            anyc |= ch
            d[o][0] += int(ch.sum()); d[o][1] += float(np.abs(yv - yb).sum())
        d['any'] += int(anyc.sum())
    cat = [k for k in by if k != 'runner']
    s = '   exposure (% rows changed fa/fb/va/vb | any):'
    for k in list(by):
        d = by[k]
        s += f"\n     {k:12s} " + ' '.join(f"{100 * d[o][0] / d['n']:5.2f}" for o in O4) + f" | {100 * d['any'] / d['n']:5.2f}" \
             + '   mean|d| on changed ' + ' '.join(f"{d[o][1] / max(d[o][0], 1):5.2f}" for o in O4)
    obs_rows = sum(by[k][o][0] for k in cat for o in O4) / sum(by[k]['n'] for k in cat) / 4
    s += f"\n     4-category obs-row changed fraction {100 * obs_rows:.2f}%"
    return s, obs_rows


if __name__ == "__main__":
    for base, var in PAIRS:
        r6lab.preds = [LE.predict(base, r) for r in runs]
        r6lab.evaluate.__globals__['preds'] = r6lab.preds
        res = r6lab.evaluate(via(var), f"{var.split('/')[-1]} vs {base.split('/')[-1]}", obs=O4)
        s, frac = exposure(base, var)
        print(s)
        loc_rate = res['all'] * sum(r['T'] for r in runs) * 4 / max(res['written'], 1)
        print(f"   local gain per changed obs-row {loc_rate:+.3f}; naive public = frac x rate = {frac * loc_rate:+.4f}")
    for name in ('r6_relax_sf', 'r6_relax_sfd', 'r7_k15_onA', 'r7_k15_alone', 'r7_drain_alone'):
        d = C6 + name
        src = Path(d, 'predict.py').read_text()
        hits = [b for b in BAD if b in src] + (["open(..'w')"] if "'w')" in src or '"w")' in src else [])
        mod = LE.load(d)
        tmax = 0.0
        for kind, init, sched in EPS[::5]:
            t0 = time.time()
            rows = mod.predict(dict(init), list(sched), {})
            tmax = max(tmax, time.time() - t0)
            assert len(rows) == len(sched) and all(np.isfinite(r[o]) for r in rows for o in O4)
        print(f"{name}: forbidden {hits} max predict() {tmax:.3f}s sha {folder_sha(Path(d))}")
