"""Candidate checks: full predict() path vs lab functions (local runs + test-like schedules), runtime per 4,000-step
episode, local per-segment deltas (all / early / late / W2 / per run) through the real folder."""
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, evaluate, LE  # noqa: E402
from r4_relax_bite import EPS, BASEP  # noqa: E402
from r4_starve import starve  # noqa: E402
from r4_relax_lab import relax  # noqa: E402

OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
CANDS = {'r4_starve': starve(), 'r4_perroute': starve(flows_starved=False),
         'r4_relax': relax(parts=['speed_load', 'flow_load', 'drain'], tau_f=1.0)}
for name, fn in CANDS.items():
    folder = f'models/release/top5/cand4/traffic/{name}'
    mod = LE.load(folder)
    bad, tmax = 0, 0.0
    cases = [(r['initial'], r['actions'], p) for r, p in zip(runs, preds)] + [(i, s, p) for (k, i, s), p in zip(EPS, BASEP)]
    for init, acts, p in cases:
        t0 = time.time()
        rows = mod.predict(dict(init), list(acts), {})
        tmax = max(tmax, time.time() - t0)
        got = {o: np.array([r[o] for r in rows]) for o in OBS4}
        ref = fn({'actions': acts, 'initial': init, 'T': len(acts)}, p, None)
        for o in OBS4:
            bad += int(not np.allclose(got[o], ref[o], atol=1e-9))
    sys.stdout.write(f"{name}: parity mismatches {bad}/{len(cases)*4}, max predict() time {tmax:.3f}s\n")

    def via_folder(r, p, c, mod=mod):
        rows = mod.predict(dict(r['initial']), list(r['actions']), {})
        return {o: np.array([x[o] for x in rows]) for o in OBS4}
    evaluate(via_folder, name + ' (folder)', obs=OBS4)
