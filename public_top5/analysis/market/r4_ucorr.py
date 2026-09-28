"""R4 lane: residual correction on the R3 base price (read-only). Two ideas, fitted separately and jointly:
  ANCHOR  D_a(t) = (y0 - y0b) * h(t),  h = (1 + t/tau_a) exp(-t/tau_a) (critically damped), y0b = base price at t=1
  UCOORD  D_u = -c * q,  q = 2nd-order unit-gain response to u = a - b (a = ir/0.1, b = tax/0.05):
          v = rho v + k (u - q); q += v   (price follows interest, not the corridor mean: off-corridor states are
          mis-placed by the base by ~ s*u/2)
Variants: A (anchor only), U (ucoord only), AU (both). Holdouts as in r4_pricefit2."""
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/market'); import r4_harness as H
import r4_pricefit2 as F2

RUNS = H.RUNS
CT = F2.CT


def anchor(r, base, tau):
    t = np.arange(1, r['T'] + 1, dtype=float)
    h = (1 + t / tau) * np.exp(-t / tau)
    return (float(r['initial']['price']) - base[0]) * h


def ucorr(r, c, k, rho, pos_only=False):
    a, b = CT[r['run_id']]
    u = a - b
    if pos_only:
        u = np.maximum(u, 0)
    q, v = 0.0, 0.0
    out = np.empty(len(u))
    for i in range(len(u)):
        v = rho * v + k * (u[i] - q)
        q += v
        out[i] = q
    return -c * out


def pred(var, P, r):
    base = H.BASE_OUT[r['run_id']]['price']
    d = np.zeros(r['T'])
    if 'A' in var:
        d += anchor(r, base, P['tau'])
    if 'U' in var:
        d += ucorr(r, P['c'], P['k'], P['rho'], 'p' in var)
    return base + d


SPEC = {'tau': (22.0, 3.0, 200.0), 'c': (10.0, -40.0, 40.0), 'k': (0.01, 1e-4, 0.5), 'rho': (0.9, 0.0, 0.995)}


def fit(var, fitm):
    names = (['tau'] if 'A' in var else []) + (['c', 'k', 'rho'] if 'U' in var else [])

    def res(x):
        P = dict(zip(names, x))
        return np.concatenate([(pred(var, P, r) - r['y']['price'])[fitm[r['run_id']]] for r in RUNS])
    best = None
    for kk in (0.003, 0.02, 0.1):
        for rr in (0.5, 0.9):
            x0 = [SPEC[n][0] if n not in ('k', 'rho') else (kk if n == 'k' else rr) for n in names]
            s = least_squares(res, x0, bounds=([SPEC[n][1] for n in names], [SPEC[n][2] for n in names]), loss='soft_l1', f_scale=3.0)
            if best is None or s.cost < best.cost:
                best = s
            if 'U' not in var:
                break
        if 'U' not in var:
            break
    return dict(zip(names, best.x))


def evaluate(var, P, mask):
    sc, sb, line = [], [], []
    for r in RUNS:
        mk = mask[r['run_id']]
        if not mk.any():
            continue
        y = r['y']['price'][mk]
        c = pred(var, P, r)[mk]; b = H.BASE_OUT[r['run_id']]['price'][mk]
        a1 = 1 / (1 + np.abs(c - y) / 6.5); b1 = 1 / (1 + np.abs(b - y) / 6.5)
        sc.append(a1); sb.append(b1); line.append(f"{r['exp']}:{a1.mean() - b1.mean():+.3f}")
    return np.concatenate(sc).mean(), np.concatenate(sb).mean(), ' '.join(line)


if __name__ == '__main__':
    var = sys.argv[1]
    for h in sys.argv[2:] or ['none', 'W1', 'E102', 'E103L800', 'SHORT', 'P1']:
        fm, tm = F2.masks(h)
        P = fit(var, fm)
        f = evaluate(var, P, fm)
        msg = f"{var} {h:9s} fit {f[0]:.4f}/{f[1]:.4f} ({f[0]-f[1]:+.4f}) {f[2]}"
        if h != 'none':
            t = evaluate(var, P, tm)
            msg += f" | HELD {t[0]-t[1]:+.4f} {t[2]}"
        print(msg, '|', {k: round(float(v), 4) for k, v in P.items()}, flush=True)
