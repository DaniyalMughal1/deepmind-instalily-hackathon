"""R7 checks through the real folders (same metrics as r6_check.py) for the over-lag follow-up and the final A."""
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
import r6_check as RC  # noqa: E402
import r6lab  # noqa: E402
from r6lab import runs, LE  # noqa: E402
from pathlib import Path  # noqa: E402

C6 = RC.C6
PAIRS = [(C6 + 'r6_relax_sfd', C6 + 'r7_overlag_onA'), (RC.R5, C6 + 'r7_overlag_alone'), (RC.R5, C6 + 'r7_overlag_onA')]
for base, var in PAIRS:
    r6lab.preds = [LE.predict(base, r) for r in runs]
    r6lab.evaluate.__globals__['preds'] = r6lab.preds
    res = r6lab.evaluate(RC.via(var), f"{var.split('/')[-1]} vs {base.split('/')[-1]}", obs=RC.O4)
    s, frac = RC.exposure(base, var)
    print(s)
    rate = res['all'] * sum(r['T'] for r in runs) * 4 / max(res['written'], 1)
    print(f"   local gain per changed obs-row {rate:+.3f}; naive public = frac x rate = {frac * rate:+.4f}")
for name in ('r7_overlag_onA', 'r7_overlag_alone'):
    d = C6 + name
    src = Path(d, 'predict.py').read_text()
    hits = [b for b in RC.BAD if b in src] + (["open(..'w')"] if "'w')" in src or '"w")' in src else [])
    mod = LE.load(d)
    tmax = 0.0
    for kind, init, sched in RC.EPS[::5]:
        t0 = time.time()
        rows = mod.predict(dict(init), list(sched), {})
        tmax = max(tmax, time.time() - t0)
        assert len(rows) == len(sched) and all(np.isfinite(r[o]) for r in rows for o in RC.O4)
    print(f"{name}: forbidden {hits} max predict() {tmax:.3f}s sha {RC.folder_sha(Path(d))}")
