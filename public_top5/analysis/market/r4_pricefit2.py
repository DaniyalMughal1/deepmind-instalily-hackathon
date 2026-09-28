"""R4 lane: general 2nd-order price law family, fitted on truth (open-loop from the reset reading) with held-out tests.
  x = a + wb*b                    (a = ir/0.1, b = tax/0.05; wb = 0 -> interest-only drive)
  m1 = EMA_t1(x), m2 = EMA_t2(x)   (fast / slow load memory, from 0 at reset)
  F = Pr - s1*m1 - s2*m2
  v = rho*v + k/(1 + cb*b) * (F - p);  p += v;   p_0 = initial price reading, v_0 = 0
Named variants fix subsets of (wb, s2, cb). Held-out: W1 (fit t<=1150), E102 (fit without E102A/B), E103L800 (fit without
E103L t>800), SHORT (fit without the 4 short runs), P1 (fit without P1). Read-only."""
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H

RUNS = H.RUNS
CT = {r['run_id']: H.ctrl(r) for r in RUNS}
NAMES = ['Pr', 's1', 't1', 's2', 't2', 'k', 'cb', 'rho', 'wb']
LO = dict(Pr=80, s1=-20, t1=1, s2=-40, t2=50, k=1e-4, cb=0, rho=0, wb=-1)
HI = dict(Pr=110, s1=60, t1=200, s2=60, t2=3000, k=0.3, cb=30, rho=0.995, wb=1)
X0 = dict(Pr=95, s1=20, t1=5, s2=5, t2=300, k=0.002, cb=1.0, rho=0.93, wb=0.0)
FIX = {'A': dict(s2=0.0, t2=300.0, wb=0.0),            # interest-only, no slow memory
       'B': dict(wb=0.0),                               # interest-only + slow memory
       'C': dict(s2=0.0, t2=300.0),                     # free tax weight, no slow memory
       'D': {}}                                         # everything free


def sim_p(P, r):
    a, b = CT[r['run_id']]
    x = a + P['wb'] * b
    n = len(a)
    out = np.empty(n)
    p, v, m1, m2 = float(r['initial']['price']), 0.0, 0.0, 0.0
    k1, k2 = 1.0 / P['t1'], 1.0 / P['t2']
    for i in range(n):
        m1 += (x[i] - m1) * k1
        m2 += (x[i] - m2) * k2
        F = P['Pr'] - P['s1'] * m1 - P['s2'] * m2
        v = P['rho'] * v + P['k'] / (1.0 + P['cb'] * b[i]) * (F - p)
        p += v
        out[i] = p
    return out


def masks(hold):
    fit, test = {}, {}
    for r in RUNS:
        t = r['t']; ok = ~np.isnan(r['y']['price']); ex = r['exp']
        T = np.zeros(len(t), bool)
        if hold == 'W1':
            T = t > 1150
        elif hold == 'E102' and ex.startswith('E102'):
            T[:] = True
        elif hold == 'E103L800' and ex == 'E103L':
            T = (t > 800) & (t <= 1150)
        elif hold == 'SHORT' and r['T'] <= 75:
            T[:] = True
        elif hold == 'P1' and ex == 'P1':
            T[:] = True
        F = ok & ~T
        if hold == 'E103L800' and ex == 'E103L':
            F = ok & (t <= 800)
        fit[r['run_id']] = F; test[r['run_id']] = ok & T
    return fit, test


def fit(var, fitm, starts=3):
    fixed = FIX[var]
    free = [n for n in NAMES if n not in fixed]

    def unpack(x):
        P = dict(fixed); P.update(dict(zip(free, x))); return P

    def res(x):
        P = unpack(x)
        return np.concatenate([(sim_p(P, r) - r['y']['price'])[fitm[r['run_id']]] for r in RUNS])
    rng = np.random.default_rng(0)
    best = None
    for j in range(starts):
        x0 = np.array([X0[n] for n in free], float)
        if j:
            x0 = x0 * np.exp(rng.normal(0, 0.4, len(x0)))
            x0 = np.clip(x0, [LO[n] + 1e-6 for n in free], [HI[n] - 1e-6 for n in free])
        s = least_squares(res, x0, bounds=([LO[n] for n in free], [HI[n] for n in free]), loss='soft_l1', f_scale=3.0, max_nfev=300)
        if best is None or s.cost < best.cost:
            best = s
    return unpack(best.x)


def evaluate(P, mask):
    sc, sb, line = [], [], []
    for r in RUNS:
        mk = mask[r['run_id']]
        if not mk.any():
            continue
        y = r['y']['price'][mk]
        c = sim_p(P, r)[mk]; b = H.BASE_OUT[r['run_id']]['price'][mk]
        a1 = 1 / (1 + np.abs(c - y) / 6.5); b1 = 1 / (1 + np.abs(b - y) / 6.5)
        sc.append(a1); sb.append(b1); line.append(f"{r['exp']}:{a1.mean() - b1.mean():+.3f}")
    return np.concatenate(sc).mean(), np.concatenate(sb).mean(), ' '.join(line)


if __name__ == '__main__':
    var = sys.argv[1]
    holds = sys.argv[2:] or ['none', 'W1', 'E102', 'E103L800', 'SHORT', 'P1']
    for h in holds:
        fm, tm = masks(h)
        P = fit(var, fm)
        s_fit = evaluate(P, fm)
        msg = f"{var} {h:9s} fit {s_fit[0]:.4f}/{s_fit[1]:.4f}"
        if h != 'none':
            s_t = evaluate(P, tm)
            msg += f" | HELD {s_t[0]:.4f} vs base {s_t[1]:.4f} ({s_t[0]-s_t[1]:+.4f}) {s_t[2]}"
        print(msg, '|', {k: round(float(v), 4) for k, v in P.items()})
