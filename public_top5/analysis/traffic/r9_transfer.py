"""R8/R9 transfer calibration: public_like bite (mean min(|delta| / local sigma, 1) per row-obs) of folder pairs, per
category, with the same episodes (seed 11, 8 per category).  R6 -> R7 bite is the calibration row (public +0.0562)."""
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402
import pubsched as PS  # noqa: E402

O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']
PAIRS = [(a, b) for a, b in (x.split(':') for x in sys.argv[1:])]
rng = np.random.default_rng(11)
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition'):
    for _ in range(8):
        init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in O4}
        EPS.append((kind, init, PS.public_like(meta, 4000, rng, kind)))
cache = {}


def pred(folder, i):
    if (folder, i) not in cache:
        kind, init, acts = EPS[i]
        rows = LE.load(folder).predict(dict(init), list(acts), {})
        cache[(folder, i)] = {o: np.array([r[o] for r in rows]) for o in O4}
    return cache[(folder, i)]


for a, b in PAIRS:
    res = {}
    for i, (kind, init, acts) in enumerate(EPS):
        pa, pb = pred(a, i), pred(b, i)
        d = res.setdefault(kind, {o: [0.0, 0, 0] for o in O4})
        for o in O4:
            dd = np.abs(pb[o] - pa[o])
            d[o][0] += float(np.sum(np.minimum(dd / sig[o], 1))); d[o][1] += len(dd); d[o][2] += int(np.sum(dd > 1e-9))
    tot = np.mean([sum(v[0] for v in d.values()) / sum(v[1] for v in d.values()) for d in res.values()])
    line = ' '.join(f"{k[:4]} {sum(v[0] for v in d.values()) / sum(v[1] for v in d.values()):.4f}" for k, d in res.items())
    per_o = ' '.join(f"{o} {np.mean([res[k][o][0] / res[k][o][1] for k in res]):.4f}" for o in O4)
    wr = np.mean([sum(v[2] for v in d.values()) / sum(v[1] for v in d.values()) for d in res.values()])
    print(f"{a.split('/')[-2]}/{a.split('/')[-1]} -> {b.split('/')[-2]}/{b.split('/')[-1]}: bite {tot:.4f} wr {wr:.3f} | {line} | {per_o}")
