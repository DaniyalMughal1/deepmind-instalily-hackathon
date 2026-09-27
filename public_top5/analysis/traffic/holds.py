"""Per-hold table for every local traffic run: action, observed and base-predicted means (last 10 rows) + per-hold speed score."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE

BASE = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R2/traffic'
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
C = ["signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort"]
for r in runs:
    p = LE.predict(BASE, r)
    A = np.array([[a[c] for c in C] for a in r['actions']])
    chg = np.r_[True, np.any(np.abs(np.diff(A, axis=0)) > 1e-9, axis=1)]
    starts = list(np.where(chg)[0]) + [len(A)]
    print(f"== {r['exp']} {r['run_id'][:6]} T={r['T']}  init={ {k: round(v,1) for k,v in r['initial'].items()} }")
    for s, e in zip(starts[:-1], starts[1:]):
        L = slice(max(s, e - 10), e)
        a = A[s]
        ya = {o: np.nanmean(r['y'][o][L]) for o in r['y']}
        pa = {o: np.nanmean(p[o][L]) for o in r['y']}
        sc = {o: np.nanmean(1/(1+np.abs(p[o][s:e]-r['y'][o][s:e])/sig[o])) for o in r['y']}
        print(f" t{s+1:4d}-{e:4d} ({e-s:3d}) sig{a[0]:.2f} lane{a[1]:.2f} toll{a[2]:.2f} ramp{a[3]:.2f} frt{a[4]:.2f} clr{a[5]:.2f} | "
              f"fa {ya['flow_a']:5.1f}/{pa['flow_a']:5.1f} fb {ya['flow_b']:5.1f}/{pa['flow_b']:5.1f} "
              f"va {ya['speed_a']:5.1f}/{pa['speed_a']:5.1f} vb {ya['speed_b']:5.1f}/{pa['speed_b']:5.1f} | sva {sc['speed_a']:.2f} svb {sc['speed_b']:.2f}")
