"""W1/W2 traffic checks: local deltas (sigma x 1 / 0.3 / 0.1, late t > 1150, per run) and public_like exposure
(pubsched, seed 11, 8 episodes per category) for each candW folder against its base; runtime per 4,000-step episode."""
import json
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402
import pubsched as PS  # noqa: E402

O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
C = 'models/release/top5/candW/traffic/'
PAIRS = [('models/release/top5/R9/traffic', C + 'w1_slowplat'),
         ('models/release/top5/R10t/traffic', C + 'w1_slowplat_onR10t'),
         ('models/release/top5/R9/traffic', 'models/release/top5/R10t/traffic'),
         (C + 'w1_slowplat', C + 'w2_bplat_onA'),
         ('models/release/top5/R9/traffic', C + 'w2_bplat_alone'),
         (C + 'w1_slowplat_onR10t', C + 'w2_bplat_onA_onR10t'),
         ('models/release/top5/R10t/traffic', C + 'w2_bplat_alone_onR10t')]
meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']
rng = np.random.default_rng(11)
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition'):
    for _ in range(8):
        init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in O4}
        EPS.append((kind, init, PS.public_like(meta, 4000, rng, kind)))
cache = {}


def pub(folder, i):
    if (folder, i) not in cache:
        kind, init, acts = EPS[i]
        t0 = time.time()
        rows = LE.load(folder).predict(dict(init), list(acts), {})
        cache[(folder, i)] = ({o: np.array([r[o] for r in rows]) for o in O4}, time.time() - t0)
    return cache[(folder, i)][0]


for b, v in PAIRS:
    pb = [LE.predict(b, r) for r in runs]
    pv = [LE.predict(v, r) for r in runs]
    line = []
    for f in (1.0, 0.3, 0.1):
        tot = cnt = lt = lc = 0.0
        per = {}
        for r, x0, x1 in zip(runs, pb, pv):
            d = np.zeros(r['T'])
            for o in O4:
                d += np.nan_to_num(1 / (1 + np.abs(x1[o] - r['y'][o]) / (f * sig[o])) - 1 / (1 + np.abs(x0[o] - r['y'][o]) / (f * sig[o])))
            d /= 4
            per[r['exp']] = d.mean()
            tot += d.sum(); cnt += r['T']
            late = r['t'] > 1150
            lt += d[late].sum(); lc += late.sum()
        line.append((tot / cnt, lt / max(lc, 1), per))
    print(f"{v.split('/')[-1]:24s} vs {b.split('/')[-1]:20s} local " + ' '.join(f"s{f}:{x[0]:+.5f}" for f, x in zip((1, .3, .1), line))
          + f" late {line[0][1]:+.5f} | " + ' '.join(f"{k}:{x:+.4f}" for k, x in line[0][2].items() if abs(x) > 1e-6))
    res = {}
    for i, (kind, init, acts) in enumerate(EPS):
        x0, x1 = pub(b, i), pub(v, i)
        a = res.setdefault(kind, [0, 0.0, 0, 0.0, 0.0])
        for o in O4:
            dd = x1[o] - x0[o]
            m = np.abs(dd) > 1e-12
            a[0] += int(m.sum()); a[1] += float(np.sum(np.minimum(np.abs(dd) / sig[o], 1.0))); a[2] += 4000
            if o.startswith('speed'):
                a[3] += float(dd[m].sum()); a[4] += int(m.sum())
    print('    public_like ' + ' '.join(f"{k[:4]} wr {a[0]/a[2]:.3f} bite {a[1]/a[2]:.4f} dv {a[3]/max(a[4],1):+.2f}" for k, a in res.items())
          + f" | mean bite {np.mean([a[1]/a[2] for a in res.values()]):.4f}")
rt = [t for (f, i), (_, t) in cache.items()]
print('runtime max per 4000-step episode', round(max(rt), 3))
