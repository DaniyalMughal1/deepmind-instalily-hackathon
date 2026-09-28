"""R4 wildlife: re-tuned predator law time constants (nested block-CV choice: corridor EMAs 10/25, starvation EMA 15 -> 30).
Refit coefficients by lstsq on observed prey, E103L t=150..1350 + P1 t=150..350 (same rows as R3's wl_pred_law).
Writes public_top5/analysis/wildlife/r4_wl_law2_coef.json."""
import sys, json
sys.path.insert(0, 'public_top5/tools')
import numpy as np, localeval as le
from scipy.signal import lfilter
R = {r['exp']: r for r in le.load_runs('wildlife')}
TAU_C, TAU_S, X0 = (10.0, 25.0), (15.0, 30.0), 100.0
PAIR = {'predator_north': 'prey_north', 'predator_south': 'prey_south'}
def ema(x, tau):
    a = np.exp(-1.0 / tau); return lfilter([1 - a], [1, -a], np.asarray(x, float), zi=[0.0])[0]
def F(r, prey):
    c = np.array([a['corridor_access'] for a in r['actions']])
    s = np.clip((X0 - np.maximum(prey, 0)) / X0, 0, None)
    return np.column_stack([ema(c, TAU_C[0]), ema(c, TAU_C[1]), ema(ema(s, TAU_S[0]), TAU_S[1]), np.ones(len(c))])
out = {}
for o, po in PAIR.items():
    X = []; Y = []
    for e, lo, hi in (('E103L', 150, 1350), ('P1', 150, 350)):
        r = R[e]; m = (r['t'] >= lo) & (r['t'] <= hi)
        X.append(F(r, r['y'][po])[m]); Y.append(r['y'][o][m])
    X = np.vstack(X); Y = np.concatenate(Y)
    cf, *_ = np.linalg.lstsq(X, Y, rcond=None)
    out[o] = [float(v) for v in cf]
    sys.stdout.write('%s %s rmse %.4f n %d\n' % (o, np.round(cf, 4).tolist(), np.sqrt(np.mean((X @ cf - Y) ** 2)), len(Y)))
json.dump({"tau_c": list(TAU_C), "tau_s": list(TAU_S), "coef": out}, open('public_top5/analysis/wildlife/r4_wl_law2_coef.json', 'w'), indent=1)
