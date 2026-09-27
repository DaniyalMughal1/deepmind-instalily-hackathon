"""Depth target shape: power law (deployed) vs alternatives, fitted on pre-W1 rows (t<=1150) and scored out-of-run on
the W1 continuation (t 1151-1280, tax 0.0125 = x 0.25). Read-only analysis; writes nothing."""
import sys, json
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/tools'); import localeval as L

BASE = 'models/release/top5/R1/market'
runs = L.load_runs('market')
st0 = [s for s in json.load(open(BASE + '/model.json'))['structure'] if s['kind'] == 'market_depth'][0]
SIG = 9.0


def ctrl(r, c):
    return np.clip(np.array([float(a.get(c, 0.0)) for a in r['actions']]), 0, {'interest_rate': .1, 'transaction_tax': .05}[c])


def shape(x, kind, q):
    x = np.clip(x, 0, None)
    if kind == 'pow':
        return x ** q
    if kind == 'mm':            # Michaelis-Menten, 1 at x = 1
        return x * (1 + q) / (x + q)
    if kind == 'exp':
        return (1 - np.exp(-x / q)) / (1 - np.exp(-1 / q))


def path(a, T, d0):
    y, d = np.empty(len(T)), float(d0)
    for i, v in enumerate(T):
        d = a * d + (1 - a) * v
        y[i] = d
    return y


def bump(g, tau, n):
    s = np.arange(1, n + 1, dtype=float)
    return g * (s / tau) * np.exp(1 - s / tau)


def law(p, kind, r):
    a, T0, B, cir, q = p
    T = T0 - B * shape(ctrl(r, 'transaction_tax') / .05, kind, q) + cir * ctrl(r, 'interest_rate') / .1
    d0 = min(max(float(r['initial']['depth']), st0['lo']), st0['hi'])
    return path(a, T, d0)


def fit(kind, tmax):
    data = [(r, (r['t'] >= 41) & (r['t'] <= tmax) & ~np.isnan(r['y']['depth'])) for r in runs]
    def res(p):
        return np.concatenate([(law(p, kind, r) - r['y']['depth'])[m] for r, m in data])
    q0s = {'pow': (0.5, 1.0), 'mm': (0.3, 1.0, 3.0), 'exp': (0.3, 0.6, 1.5)}[kind]
    qlo, qhi = {'pow': (0.2, 3.0), 'mm': (0.01, 50.0), 'exp': (0.02, 20.0)}[kind]
    best = None
    for a0 in (0.8, 0.87, 0.93):
        for q0 in q0s:
            s = least_squares(res, [a0, 90, 48, 0, q0], bounds=([0, 0, -200, -100, qlo], [0.995, 200, 200, 100, qhi]))
            if best is None or s.cost < best.cost:
                best = s
    return best.x


def score(p, kind, sel_fn):
    sc, er = [], []
    for r in runs:
        y = law(p, kind, r) + bump(st0['bump_g'], st0['bump_tau'], r['T'])
        y = np.clip(y, st0['lo'], st0['hi'])
        m = sel_fn(r) & ~np.isnan(r['y']['depth'])
        e = (y - r['y']['depth'])[m]
        sc.append(1 / (1 + np.abs(e) / SIG)); er.append(e)
    e = np.concatenate(er)
    return float(np.mean(np.concatenate(sc))), float(np.median(e)), len(e)


out = {}
deployed = [st0['a'], st0['T0'], st0['B'], st0['c_ir'], st0['k']]
for tag, p, kind in [('deployed_pow', deployed, 'pow')] + [(f'{k}_fit_t1150', fit(k, 1150), k) for k in ('pow', 'mm', 'exp')] + \
        [(f'{k}_fit_all', fit(k, 99999), k) for k in ('pow', 'mm', 'exp')]:
    row = {'params': [round(float(v), 4) for v in p]}
    for sname, fn in (('t41_1150', lambda r: (r['t'] >= 41) & (r['t'] <= 1150)), ('W1', lambda r: r['t'] > 1150),
                      ('W1_settled', lambda r: r['t'] > 1190), ('all_t11', lambda r: r['t'] > 10)):
        row[sname] = [round(v, 4) if isinstance(v, float) else v for v in score(p, kind, fn)]
    xs = np.array([0, 0.006, 0.1, 0.25, 0.5, 0.75, 1.0])
    row['target_ir0'] = [round(float(p[1] - p[2] * shape(np.array([x]), kind, p[4])[0]), 2) for x in xs]
    out[tag] = row
    print(tag, json.dumps(row))
