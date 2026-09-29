"""R7/R8 traffic checks: forbidden tokens, runtime per 4,000-step public_like / runner episode, finiteness, folder shas
for A (cand6/r6_relax_sfd) and the R8 follow-ups under cand7/traffic."""
import json
import sys
import time
from pathlib import Path
import numpy as np
sys.path.insert(0, 'public_top5/tools')
sys.path.insert(0, 'build')
import localeval as LE  # noqa: E402
import pubsched as PS  # noqa: E402
from mkvariant import folder_sha  # noqa: E402
from _runner import schedule  # noqa: E402

O4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
BAD = ['print(', 'pickle.', 'sklearn', 'joblib', 'subprocess', 'np.NaN', 'np.float_']
meta = json.load(open('static/kit_meta.json'))['traffic']
census = json.load(open('static/census_summary.json'))['traffic']['stats']
FOLDERS = ['models/release/top5/cand6/traffic/r6_relax_sfd'] + \
    [f'models/release/top5/cand7/traffic/{n}' for n in ('r8_drainfree_onA', 'r8_drainfree_alone', 'r8_overlag_onA', 'r8_overlag_alone')]
rng = np.random.default_rng(5)
EPS = []
for kind in ('sustained', 'order', 'recovery', 'composition', 'runner'):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    EPS.append((init, schedule(meta, 4000, rng) if kind == 'runner' else PS.public_like(meta, 4000, rng, kind)))
for d in FOLDERS:
    src = Path(d, 'predict.py').read_text()
    hits = [b for b in BAD if b in src] + (["open(..'w')"] if "'w')" in src or '"w")' in src else [])
    mod = LE.load(d)
    tmax = 0.0
    for init, sched in EPS:
        t0 = time.time()
        rows = mod.predict(dict(init), list(sched), {})
        tmax = max(tmax, time.time() - t0)
        assert len(rows) == len(sched) and all(np.isfinite(r[o]) for r in rows for o in O4)
    kinds = [s['kind'] for s in mod._MODEL['structure']]
    sys.stdout.write(f"{d.split('/')[-1]}: forbidden {hits} max predict() {tmax:.3f}s structure {kinds} sha {folder_sha(Path(d))}\n")
