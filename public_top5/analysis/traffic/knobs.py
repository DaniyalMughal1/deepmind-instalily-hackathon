"""Simple speed knobs on the base: best shift / scale per control-gated regime (all rows, late rows)."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE
BASE = 'models/release/top5/R2/traffic'
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
ctl = lambda r, c: np.array([a[c] for a in r['actions']])
masks = {
    'ramp>0': lambda r: ctl(r, 'ramp_metering') > 0,
    'ramp==0': lambda r: ctl(r, 'ramp_metering') == 0,
    'ramp in (0,.6]': lambda r: (ctl(r, 'ramp_metering') > 0) & (ctl(r, 'ramp_metering') <= 0.6),
    'ramp>.6': lambda r: ctl(r, 'ramp_metering') > 0.6,
    'lane>=.4': lambda r: ctl(r, 'lane_closure') >= 0.4,
    'lane<.4&ramp>0': lambda r: (ctl(r, 'lane_closure') < 0.4) & (ctl(r, 'ramp_metering') > 0),
    'sig in [.3,.7]&ramp>0': lambda r: (np.abs(ctl(r, 'signal_timing') - .5) <= .2) & (ctl(r, 'ramp_metering') > 0),
}
for name, mf in masks.items():
    tab = LE.knob_table(BASE, runs, sig, 1150, mf)
    for o in ('speed_a', 'speed_b'):
        a, l = tab[o]['all'], tab[o].get('late', {})
        print(f"{name:22s} {o} n{tab[o]['n']:5d} nl{tab[o]['n_late']:4d} | all sc {a['score']:.3f} shift {a['best_shift']:+6.2f} ({a['gain_shift']:+.4f}) scale {a['best_scale']:.2f} ({a['gain_scale']:+.4f})"
              + (f" | late sc {l['score']:.3f} shift {l['best_shift']:+6.2f} ({l['gain_shift']:+.4f}) scale {l['best_scale']:.2f} ({l['gain_scale']:+.4f})" if l else ''))
