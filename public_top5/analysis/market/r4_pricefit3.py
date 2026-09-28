"""R4 lane: 2nd-order price law family with tax-dependent momentum (read-only; fitted on truth, open-loop from the
reset reading, held-out tests as in r4_pricefit2).
  m1 = EMA_t1(a) (a = ir/0.1)                    target  F = Pr - s1*m1 - S
  v = (rho0 - drho*b) v + k/(1 + cb*b) (F - p);  p += v;  p_0 = initial reading, v_0 = 0
  S (crash memory, variant G only): S += cS*max(-v, 0) - S/tS
Variants: E (S off), G (S on), E2/G2 (two-stage pipeline m1 = EMA_t1(EMA_t1(a)))."""
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H
import r4_pricefit2 as F2

RUNS = H.RUNS
CT = F2.CT
NAMES = ['Pr', 's1', 't1', 'k', 'cb', 'rho0', 'drho', 'cS', 'tS', 'wb']
LO = dict(Pr=80, s1=-10, t1=1, k=1e-4, cb=0, rho0=0, drho=-0.5, cS=0, tS=5, wb=-1)
HI = dict(Pr=110, s1=60, t1=200, k=0.3, cb=30, rho0=0.995, drho=0.9, cS=50, tS=3000, wb=1)
X0 = dict(Pr=93, s1=20, t1=5, k=0.002, cb=0.5, rho0=0.95, drho=0.05, cS=1.0, tS=200, wb=0.0)
FIX = {'E': dict(cS=0.0, tS=100.0, wb=0.0), 'G': dict(wb=0.0), 'E2': dict(cS=0.0, tS=100.0, wb=0.0), 'G2': dict(wb=0.0),
       'Ew': dict(cS=0.0, tS=100.0)}


def sim_p(P, r, two=False):
    a, b = CT[r['run_id']]
    x = a + P.get('wb', 0.0) * b
    n = len(a)
    out = np.empty(n)
    p, v, m0, m1, S = float(r['initial']['price']), 0.0, 0.0, 0.0, 0.0
    k1 = 1.0 / P['t1']; kS = 1.0 / P['tS']
    for i in range(n):
        if two:
            m0 += (x[i] - m0) * k1; m1 += (m0 - m1) * k1
        else:
            m1 += (x[i] - m1) * k1
        F = P['Pr'] - P['s1'] * m1 - S
        v = (P['rho0'] - P['drho'] * b[i]) * v + P['k'] / (1.0 + P['cb'] * b[i]) * (F - p)
        p += v
        S += P['cS'] * max(-v, 0.0) - S * kS
        out[i] = p
    return out


def fit(var, fitm, starts=4):
    fixed = FIX[var]; two = var.endswith('2')
    free = [n for n in NAMES if n not in fixed]

    def unpack(x):
        P = dict(fixed); P.update(dict(zip(free, x))); return P

    def res(x):
        P = unpack(x)
        return np.concatenate([(sim_p(P, r, two) - r['y']['price'])[fitm[r['run_id']]] for r in RUNS])
    rng = np.random.default_rng(1)
    best = None
    for j in range(starts):
        x0 = np.array([X0[n] for n in free], float)
        if j:
            x0 = x0 + np.abs(x0) * rng.normal(0, 0.3, len(x0))
        x0 = np.clip(x0, [LO[n] + 1e-6 for n in free], [HI[n] - 1e-6 for n in free])
        s = least_squares(res, x0, bounds=([LO[n] for n in free], [HI[n] for n in free]), loss='soft_l1', f_scale=3.0, max_nfev=300)
        if best is None or s.cost < best.cost:
            best = s
    return unpack(best.x)


def evaluate(P, mask, two=False):
    sc, sb, line = [], [], []
    for r in RUNS:
        mk = mask[r['run_id']]
        if not mk.any():
            continue
        y = r['y']['price'][mk]
        c = sim_p(P, r, two)[mk]; b = H.BASE_OUT[r['run_id']]['price'][mk]
        a1 = 1 / (1 + np.abs(c - y) / 6.5); b1 = 1 / (1 + np.abs(b - y) / 6.5)
        sc.append(a1); sb.append(b1); line.append(f"{r['exp']}:{a1.mean() - b1.mean():+.3f}")
    return np.concatenate(sc).mean(), np.concatenate(sb).mean(), ' '.join(line)


if __name__ == '__main__':
    var = sys.argv[1]; two = var.endswith('2')
    holds = sys.argv[2:] or ['none', 'W1', 'E102', 'E103L800', 'SHORT', 'P1']
    for h in holds:
        fm, tm = F2.masks(h)
        P = fit(var, fm)
        s_fit = evaluate(P, fm, two)
        msg = f"{var} {h:9s} fit {s_fit[0]:.4f}/{s_fit[1]:.4f}"
        if h != 'none':
            s_t = evaluate(P, tm, two)
            msg += f" | HELD {s_t[0]:.4f} vs base {s_t[1]:.4f} ({s_t[0]-s_t[1]:+.4f}) {s_t[2]}"
        print(msg, '|', {k: round(float(v), 4) for k, v in P.items()}, flush=True)
