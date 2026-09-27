"""Calibrate mimic-schedule bite against a known public result: st7 V0 flows vs st4 (+0.0107 public).
Expected gain on mimic schedules if truth = st7 flow on changed rows (the admitted-demand identity)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from bite import EPS, BASEP, LE  # noqa
st4 = LE.load('models/release/st4/traffic')
SIGF = {'flow_a': 8.729, 'flow_b': 7.861}
by = {}
for (kind, init, sched), p7 in zip(EPS, BASEP):
    rows = st4.predict(dict(init), list(sched), {})
    p4 = {o: np.array([r[o] for r in rows]) for o in SIGF}
    b = by.setdefault(kind, [0, 0, 0.0])
    for o in SIGF:
        w = p4[o] != p7[o]
        b[0] += len(w); b[1] += int(w.sum())
        # truth = st7 value: gain per row = 1 - s(st4)
        b[2] += float((1 - 1 / (1 + np.abs(p4[o][w] - p7[o][w]) / SIGF[o])).sum())
    for o in ('speed_a', 'speed_b'):
        assert np.array_equal(np.array([r[o] for r in rows]), p7[o])
tot = [0, 0, 0.0]
for k, v in by.items():
    print(f"{k:12s} flow rows changed {v[1]/v[0]:.3f}  sys-equiv if truth=st7 {v[2]/v[0]/2:+.4f}")
    if k != 'runner':
        tot = [tot[0]+v[0], tot[1]+v[1], tot[2]+v[2]]
print(f"4-category mean: changed {tot[1]/tot[0]:.3f} sys-equiv {tot[2]/tot[0]/2:+.4f}   (public observed +0.0107)")
