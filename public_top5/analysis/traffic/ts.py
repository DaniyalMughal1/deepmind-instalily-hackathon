"""Print a time-series window of one run: action summary, truth and base prediction."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE
BASE = 'models/release/top5/R2/traffic'
exp, t1, t2 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
step = int(sys.argv[4]) if len(sys.argv) > 4 else 1
runs = {r['exp']: r for r in LE.load_runs('traffic')}
r = runs[exp]
p = LE.predict(BASE, r)
for t in range(t1, t2 + 1, step):
    i = t - 1
    a = r['actions'][i]
    print(f"t{t:4d} sig{a['signal_timing']:.2f} lane{a['lane_closure']:.2f} toll{a['toll']:.2f} ramp{a['ramp_metering']:.2f} frt{a['freight_priority']:.2f} clr{a['clearance_effort']:.2f} | "
          + " ".join(f"{o[0]}{o[-1]} {r['y'][o][i]:5.1f}/{p[o][i]:5.1f}" for o in r['y']))
