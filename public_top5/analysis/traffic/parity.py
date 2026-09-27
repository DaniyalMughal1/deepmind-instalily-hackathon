"""Parity: candidates vs (base + Shadow layer.apply / analysis masks) on local runs + test-like schedules; flows byte-identical."""
import sys
import time
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from bite import EPS, BASEP, LE, LY, DEP  # noqa
from speedlab import runs, preds  # noqa
from speedlab2 import trs1_ov  # noqa

CAND = {'trs1': None, 'trs1_ovg': dict(W=60), 'trs1_ovg_k15': dict(W=60, K=15)}
cases = [(r['initial'], r['actions'], p) for r, p in zip(runs, preds)] + [(i, s, p) for (k, i, s), p in zip(EPS, BASEP)]
for name, kw in CAND.items():
    mod = LE.load(f'models/release/top5/cand/traffic/{name}')
    bad, nwrit, tt = 0, 0, 0.0
    for init, acts, p in cases:
        t0 = time.time()
        rows = mod.predict(dict(init), list(acts), {})
        tt += time.time() - t0
        got = {o: np.array([r[o] for r in rows]) for o in p}
        for o in ('flow_a', 'flow_b'):
            bad += int(got[o].tobytes() != np.asarray(p[o], float).tobytes())
        if kw is None:
            ref = LY.apply(DEP, acts, init, {o: np.asarray(p[o], float) for o in p})
        else:
            A = LY._matrix(DEP, acts)
            m, q2 = LY.qualifying(DEP, A)
            c = {'A': A, 'm': m, 'q2': q2, 'since': LY._since_change(A, 1e-9)}
            ref = trs1_ov(**kw)({'actions': acts}, p, c)
        for o in ('speed_a', 'speed_b'):
            bad += int(not np.array_equal(got[o], np.asarray(ref[o], float)))
            nwrit += int(np.sum(got[o] != p[o]))
    print(f"{name:14s} cases {len(cases)} mismatches {bad} written speed-steps {nwrit} predict time {tt:.1f}s ({tt/len(cases):.3f}s/case)")
