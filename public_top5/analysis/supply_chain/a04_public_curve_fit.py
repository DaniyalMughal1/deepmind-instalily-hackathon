"""Which hypothetical public-truth families reproduce the observed public retail gains (1->0.85: +0.0030, 0.85->0.70: +0.0030
on the retail observable = +0.0010 system each), and what they predict for further scale steps. Speculative (read-only)."""
import sys, json
sys.path.insert(0, 'public_top5/tools'); sys.path.insert(0, 'build')
import numpy as np
import localeval as le
from _runner import schedule

meta = json.loads(open('static/kit_meta.json').read())['supply_chain']
census = json.loads(open('static/census_summary.json').read())['supply_chain']['stats']
rng = np.random.default_rng(11)
mod = le.load('models/release/st2/supply_chain')
P = []
for ep in range(24):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sch = schedule(meta, 4000, rng)
    P.append(np.array([row['inventory_retail'] for row in mod.predict(dict(init), list(sch), {})]))
P = np.concatenate(P)
A = [1.0, 0.85, 0.7, 0.55, 0.5, 0.4, 0.3, 0.2, 0.0]
res = []
for sig in (290.95, 200.0, 120.0, 60.0):
    for f0 in (0.0, 0.2, 0.4, 0.6, 0.8):
        for k in (0.2, 0.4, 0.6, 0.8, 1.0):
            for s in (0.3, 0.8):
                g = np.random.default_rng(3)
                z = g.random(len(P)) < f0
                y = np.where(z, 0.0, P * k * np.exp(s * g.standard_normal(len(P)) - s * s / 2))
                S = [float(np.mean(1 / (1 + np.abs(a * P - y) / sig))) for a in A]
                d1, d2 = S[1] - S[0], S[2] - S[1]
                res.append((sig, f0, k, s, d1, d2, [x - S[2] for x in S]))
ok = [r for r in res if 0.0022 <= r[4] <= 0.0038 and 0.0022 <= r[5] <= 0.0038 and abs(r[4] - r[5]) <= 0.0008]
print('families consistent with public d1~d2~+0.0030 (retail obs units):', len(ok), 'of', len(res))
print('sigma  f0   k    s    d1      d2   | S(a)-S(0.7) for a in', A)
for r in ok:
    print('%5.0f %.1f %.1f %.1f %+.4f %+.4f | ' % r[:6] + ' '.join('%+.4f' % x for x in r[6]))
print('closest 15 by |d1-.003|+|d2-.003|:')
for r in sorted(res, key=lambda r: abs(r[4] - 0.003) + abs(r[5] - 0.003))[:15]:
    print('%5.0f %.1f %.1f %.1f %+.4f %+.4f | ' % r[:6] + ' '.join('%+.4f' % x for x in r[6]))
print('mean pred (st2) %.1f, frac>0 %.2f' % (P.mean(), (P > 0).mean()))
