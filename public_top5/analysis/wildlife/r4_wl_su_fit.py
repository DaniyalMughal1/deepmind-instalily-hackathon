"""R4 wildlife: fit the predator start-up excess model (wl_pred_su) on all 6 real runs, t <= 150.
Residual target: observed predator - R3 law evaluated on the R3 chain's own prey forecast (deploy mode), taper (100,150)
inside the fit, soft_l1 loss (f_scale 0.1). Writes public_top5/analysis/wildlife/r4_wl_su_params.json."""
import sys, json
sys.path.insert(0, 'public_top5/tools')
import numpy as np, localeval as le
from scipy.signal import lfilter
from scipy.optimize import least_squares
runs = le.load_runs('wildlife')
R3 = 'models/release/top5/R3/wildlife'
LAWST = json.load(open(R3 + '/model.json'))['structure'][-1]
assert LAWST['kind'] == 'wl_pred_law'
PR = ['predator_north', 'predator_south']
PAIR = LAWST['prey_of']
def ema(x, tau):
    a = np.exp(-1.0 / tau); return lfilter([1 - a], [1, -a], np.asarray(x, float), zi=[0.0])[0]
def ctrl(r, c): return np.array([float(a[c]) for a in r['actions']])
def law(r, prey, o):
    c = ctrl(r, 'corridor_access'); s = np.clip((100 - np.maximum(prey, 0)) / 100, 0, None)
    X = np.column_stack([ema(c, 6), ema(c, 40), ema(ema(s, 10), 40), np.ones(len(c))])
    return np.clip(X @ np.array(LAWST['coef'][o]), 1.3, 2.6)
LAW = {}
for r in runs:
    p = le.predict(R3, r)
    for o in PR: LAW[(r['run_id'], o)] = law(r, p[PAIR[o]], o)
def excess(th, r, o):
    w, t1, t2, kc, kq, c0 = th
    c = ctrl(r, 'corridor_access'); q = ctrl(r, 'hunting_quota')
    extra = kc * c + kq * q / 8
    t = np.arange(1, r['T'] + 1); tap = np.clip((150 - t) / 50.0, 0, 1)
    return (r['initial'][o] - c0) * (w * np.exp(-np.cumsum(1 / t1 + extra)) + (1 - w) * np.exp(-np.cumsum(1 / t2 + extra))) * tap
def resid(th):
    out = []
    for r in runs:
        n = min(r['T'], 150)
        for o in PR:
            e = LAW[(r['run_id'], o)][:n] + excess(th, r, o)[:n] - r['y'][o][:n]
            out.append(e[~np.isnan(e)])
    return np.concatenate(out)
f = least_squares(resid, [0.5, 8, 32, 0.026, 0.003, 2.2], bounds=([0, 1, 5, -0.2, -0.2, 0], [1, 60, 400, 0.3, 0.3, 5]), loss='soft_l1', f_scale=0.1)
w, t1, t2, kc, kq, c0 = [float(x) for x in f.x]
out = {"w": w, "tau": [t1, t2], "kc": kc, "kq": kq, "c0": c0, "t_a": 100, "t_b": 150, "y0_lo": 6.0, "y0_hi": 17.0}
json.dump(out, open('public_top5/analysis/wildlife/r4_wl_su_params.json', 'w'), indent=1)
sys.stdout.write(json.dumps(out) + '\n')
