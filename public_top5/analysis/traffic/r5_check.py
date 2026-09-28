"""R5/R6 traffic candidate checks through the real folders: local deltas (all / early / late / W2 / per run) vs each
candidate's own base, runtime per 4,000-step test-like episode, forbidden-token scan, folder shas."""
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
sys.path.insert(0, 'public_top5/tools')
from r4lab import runs, LE  # noqa: E402
import r4lab  # noqa: E402
from r4_relax_bite import EPS  # noqa: E402
from mkvariant import folder_sha  # noqa: E402
from pathlib import Path  # noqa: E402

OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
R3 = 'models/release/top5/R3/traffic'
C = 'models/release/top5/cand5/traffic/'
PAIRS = [(R3, C + 'r5_starve'), (C + 'r5_starve', C + 'r6_k15_onA'), (R3, C + 'r6_k15_alone'), (R3, C + 'r6_k15_onA')]
BAD = ['print(', 'pickle.', 'sklearn', 'joblib', 'subprocess', 'np.NaN', 'np.float_']


def via(folder):
    def fn(r, p, c):
        return LE.predict(folder, r)
    return fn


for base, var in PAIRS:
    r4lab.preds = [LE.predict(base, r) for r in runs]
    r4lab.evaluate.__globals__['preds'] = r4lab.preds
    r4lab.evaluate(via(var), f"{var.split('/')[-1]} vs {base.split('/')[-1]}", obs=OBS4)
for name in ('r5_starve', 'r6_k15_onA', 'r6_k15_alone'):
    d = C + name
    src = Path(d, 'predict.py').read_text()
    hits = [b for b in BAD if b in src] + (["open(..'w')"] if "'w')" in src or '"w")' in src else [])
    mod = LE.load(d)
    tmax = 0.0
    for kind, init, sched in EPS[:8]:
        t0 = time.time()
        rows = mod.predict(dict(init), list(sched), {})
        tmax = max(tmax, time.time() - t0)
        assert len(rows) == len(sched) and all(np.isfinite(r[o]) for r in rows for o in OBS4)
    sys.stdout.write(f"{name}: forbidden {hits} max predict() {tmax:.3f}s sha {folder_sha(Path(d))}\n")
