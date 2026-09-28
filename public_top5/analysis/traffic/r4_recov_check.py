"""r4_recov candidate checks: full predict() path vs the lab function (local runs + test-like schedules), max runtime per
4,000-step episode, local deltas through the real folder (all / early / late / W2 / per run), per-event table, and bite."""
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4lab import runs, preds, evaluate, LE  # noqa: E402
from r4_relax_bite import EPS, BASEP, bite  # noqa: E402
from r4_recov_lab import recov  # noqa: E402
from r4_recov_build import CANDS  # noqa: E402

OBS4 = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
if __name__ == '__main__':
    for name, kw in CANDS.items():
        folder = f'models/release/top5/cand4/traffic/{name}'
        mod = LE.load(folder)
        fn = recov(**kw)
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
        bite(via_folder, name + ' (folder)')
