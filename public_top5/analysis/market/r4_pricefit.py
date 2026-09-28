"""R4 lane: structured price dynamics fitted on truth (simulation error from the reset reading), compared with the
R3 base price per run / segment at sigma 6.5. Models (all open-loop, p_0 = initial price reading):
  M1  damped oscillator: m = EMA_tm(a); F = Pr - s*m; v = rho v + k/(1 + cb b) (F - p); p += v
  M2  M1 + stress stock S charged by (a - b)+ : S += rin*(a-b)+ - S/tS ; F -= S
Usage: python r4_pricefit.py M1|M2 [holdout]   holdout in {none, W1, E102, E103L800}. Read-only."""
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H

RUNS = H.RUNS
CT = {r['run_id']: H.ctrl(r) for r in RUNS}


def sim(model, prm, r):
    a, b = CT[r['run_id']]
    n = len(a)
    y0 = float(r['initial']['price'])
    out = np.empty(n)
    if model == 'M1':
        Pr, s, tm, k, cb, rho = prm; tS = 1.0; rin = 0.0
    else:
        Pr, s, tm, k, cb, rho, rin, tS = prm
    p, v, m, S = y0, 0.0, 0.0, 0.0
    for i in range(n):
        m += (a[i] - m) / tm
        S += rin * max(a[i] - b[i], 0.0) - S / tS
        F = Pr - s * m - S
        v = rho * v + k / (1.0 + cb * b[i]) * (F - p)
        p += v
        out[i] = p
    return out


def masks(hold):
    fit, test = {}, {}
    for r in RUNS:
        t = r['t']; ok = ~np.isnan(r['y']['price'])
        if hold == 'W1':
            fm = ok & (t <= 1150); tm_ = ok & (t > 1150)
        elif hold == 'E102':
            fm = ok & (not r['exp'].startswith('E102')); tm_ = ok & r['exp'].startswith('E102')
        elif hold == 'E103L800':
            fm = ok & ((t <= 800) if r['exp'] == 'E103L' else True); tm_ = ok & (t > 800) & (t <= 1150) & (r['exp'] == 'E103L')
        else:
            fm = ok; tm_ = np.zeros(len(t), bool)
        fit[r['run_id']] = np.asarray(fm, bool) & np.ones(len(t), bool); test[r['run_id']] = np.asarray(tm_, bool) & np.ones(len(t), bool)
    return fit, test


def fit(model, fitm):
    def res(prm):
        return np.concatenate([(sim(model, prm, r) - r['y']['price'])[fitm[r['run_id']]] for r in RUNS])
    x0s = {'M1': [[95, 24, 30, 0.01, 1.0, 0.9], [95, 20, 10, 0.003, 0.5, 0.95], [95, 30, 60, 0.02, 2.0, 0.8]],
           'M2': [[95, 20, 30, 0.01, 1.0, 0.9, 0.3, 100], [95, 20, 10, 0.003, 0.5, 0.95, 0.5, 300], [95, 25, 60, 0.02, 2.0, 0.8, 0.1, 50]]}[model]
    lo = {'M1': [80, 0, 1, 1e-4, 0, 0], 'M2': [80, 0, 1, 1e-4, 0, 0, 0, 2]}[model]
    hi = {'M1': [110, 60, 400, 0.5, 20, 0.995], 'M2': [110, 60, 400, 0.5, 20, 0.995, 5, 2000]}[model]
    best = None
    for x0 in x0s:
        s = least_squares(res, x0, bounds=(lo, hi), loss='soft_l1', f_scale=3.0, max_nfev=400)
        if best is None or s.cost < best.cost:
            best = s
    return best.x


def report(model, prm, testm, tag):
    tot_b, tot_c = [], []
    line = []
    for r in RUNS:
        mk = testm[r['run_id']]
        if not mk.any():
            continue
        y = r['y']['price'][mk]
        c = sim(model, prm, r)[mk]; b = H.BASE_OUT[r['run_id']]['price'][mk]
        sc = 1 / (1 + np.abs(c - y) / 6.5); sb = 1 / (1 + np.abs(b - y) / 6.5)
        tot_b.append(sb); tot_c.append(sc)
        line.append(f"{r['exp']}:{sc.mean():.3f}/{sb.mean():.3f}")
    print(f"{tag}: model/base " + ' '.join(line) + f"  pooled {np.concatenate(tot_c).mean():.4f}/{np.concatenate(tot_b).mean():.4f}")


if __name__ == '__main__':
    model = sys.argv[1]; hold = sys.argv[2] if len(sys.argv) > 2 else 'none'
    fitm, testm = masks(hold)
    prm = fit(model, fitm)
    print(model, hold, 'params', np.round(prm, 4).tolist())
    report(model, prm, fitm, 'fit rows')
    if hold != 'none':
        report(model, prm, testm, 'HELD-OUT rows')
