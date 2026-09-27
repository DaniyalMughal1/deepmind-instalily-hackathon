"""Public-proxy for price_y0anchor: test-like 4,000-step schedules (build/_runner.schedule, census initial readings).
Assume truth = candidate price + eps (eps Laplace, scale s) and score both with sigma 6.5 (public price sigma est.);
also the reverse (truth = base + eps) as the downside if the base's fixed reset path were right. Read-only."""
import sys, json, importlib.util
from pathlib import Path
import numpy as np
ROOT = Path('.').resolve(); sys.path.insert(0, str(ROOT / 'build'))
from _runner import schedule
meta = json.loads((ROOT / 'static/kit_meta.json').read_text())['market']
census = json.loads((ROOT / 'static/census_summary.json').read_text())['market']['stats']
def load(f, n):
    sp = importlib.util.spec_from_file_location(n, str(ROOT / f / 'predict.py')); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
B = load('models/release/top5/R1/market', 'b'); C = load(sys.argv[1], 'c')
rng = np.random.default_rng(7)
d = []
for _ in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    s = schedule(meta, 4000, rng)
    d.append(np.array([r['price'] for r in C.predict(dict(init), list(s), {})]) - np.array([r['price'] for r in B.predict(dict(init), list(s), {})]))
d = np.concatenate(d)
print('rows', len(d), 'frac changed %.4f  mean |d| on changed rows %.2f' % ((d != 0).mean(), np.abs(d[d != 0]).mean()))
for s in (0.7, 2.0, 4.0, 8.0):
    eps = rng.laplace(0, s, len(d))
    up = np.mean(1 / (1 + np.abs(eps) / 6.5)) - np.mean(1 / (1 + np.abs(eps - d) / 6.5))
    dn = np.mean(1 / (1 + np.abs(eps + d) / 6.5)) - np.mean(1 / (1 + np.abs(eps) / 6.5))
    print(f'eps Laplace {s}: price gain if anchor right {up:+.4f} (system {up/3:+.4f}); if base reset path right {dn:+.4f} (system {dn/3:+.4f})')
