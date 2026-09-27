"""Public-proxy for depth_exp: test-like 4,000-step schedules (build/_runner.schedule, census initial readings).
Assume truth = candidate depth + eps (eps Laplace, scale s) and score both models with sigma 9 (public depth sigma est.).
Also the reverse (truth = base + eps) as the downside if the power law were right. Read-only."""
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
db, dc, tax = [], [], []
for _ in range(40):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    s = schedule(meta, 4000, rng)
    db.append(np.array([r['depth'] for r in B.predict(dict(init), list(s), {})]))
    dc.append(np.array([r['depth'] for r in C.predict(dict(init), list(s), {})]))
    tax.append(np.array([a['transaction_tax'] for a in s]))
db, dc, tax = map(np.concatenate, (db, dc, tax)); d = dc - db
print('rows', len(d), 'frac |d|>1: %.3f  >3: %.3f  >5: %.3f  mean d %.3f' % ((abs(d) > 1).mean(), (abs(d) > 3).mean(), (abs(d) > 5).mean(), d.mean()))
x = tax / .05
for lo, hi in ((0, 1e-9), (1e-9, .1), (.1, .3), (.3, .6), (.6, .95), (.95, 1.01)):
    m = (x >= lo) & (x < hi); print(f'x in [{lo:.2f},{hi:.2f}) share {m.mean():.3f} mean d {d[m].mean() if m.any() else 0:+.2f}')
for s in (0.7, 2.0, 4.0, 8.0):
    eps = rng.laplace(0, s, len(d))
    up = np.mean(1 / (1 + np.abs(eps) / 9)) - np.mean(1 / (1 + np.abs(eps - d) / 9))     # truth = cand + eps
    dn = np.mean(1 / (1 + np.abs(eps + d) / 9)) - np.mean(1 / (1 + np.abs(eps) / 9))     # truth = base + eps
    print(f'eps Laplace {s}: depth gain if exp law right {up:+.4f} (system {up/3:+.4f}); if power law right {dn:+.4f} (system {dn/3:+.4f})')
