"""Tie-stock mechanism extension of social_contagion_compartments: T (built by bridge effort seeding*bridge) also
recruits community a (ta), optionally via a deliberation delay. Conditional refit of {ta, tb, tauT} (17 others held at
best-public) on chosen rows; out-of-sample check on W1 (t>1150 of E103L) and the W2 fresh reset."""
import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/tools')
import localeval as le

F = 'models/release/best_public/social_contagion'
M = json.loads(Path(F, 'model.json').read_text())
ST = M['structure'][0]
TH0 = dict(ST['theta'])
runs = le.load_runs('social_contagion')
sig = le.sigmas(runs)
OBS = ('adopters_a', 'adopters_b')


def controls(actions):
    U = np.zeros((len(actions), 3))
    for i, a in enumerate(actions):
        for j, c in enumerate(('seeding', 'incentive', 'bridge_outreach')):
            U[i, j] = float(a.get(c, 0.0))
    return U


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    ta = th.get("ta", 0.0)
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Ha = Hb = Pa = Pb = 0.0
    Qa = [0.0] * K
    Qb = [0.0] * K
    Ra = Rb = T = E = 0.0
    n = len(U)
    out = np.empty((n, 2))
    half = 1.0 / pnorm
    for t in range(n):
        s, inc, br = U[t, 0], U[t, 1], U[t, 2]
        L = s * (1.0 - br)
        B = s * br
        fa = 1.0 - (Ma + sum(Qa) + Ra) / Na
        fb = 1.0 - (Mb + sum(Qb) + Rb) / Nb
        fa = fa if fa > 0.0 else 0.0
        fb = fb if fb > 0.0 else 0.0
        Ja = fa * (sa * L + wa * Ma + xba * Mb + ta * T)
        Jb = fb * (sb * L + wb * Mb + xab * Ma + tb * T)
        T += B - T / tauT
        ra = Qa[K - 1] * rate
        rb = Qb[K - 1] * rate
        for k in range(K - 1, 0, -1):
            Qa[k] += (Qa[k - 1] - Qa[k]) * rate
            Qb[k] += (Qb[k - 1] - Qb[k]) * rate
        Qa[0] += Ja - Qa[0] * rate
        Qb[0] += Jb - Qb[0] * rate
        conv = k0 + k1 * inc - kE * E
        conv = 1.0 if conv > 1.0 else (0.0 if conv < 0.0 else conv)
        oa = ra * conv
        ob = rb * conv
        pa = Pa / Ha if Ha > 1e-9 else 0.0
        pb = Pb / Hb if Hb > 1e-9 else 0.0
        ga = pa - inc
        gb = pb - inc
        ha = dH * Ha * half * ga if ga > 0.0 else 0.0
        hb = dH * Hb * half * gb if gb > 0.0 else 0.0
        ca = da * Ma + ha
        cb = db * Mb + hb
        la = da * Ha + ha
        lb = db * Hb + hb
        Pa -= pa * la
        Pb -= pb * lb
        Ha -= la
        Hb -= lb
        if inc > 0.0:
            Ha += oa
            Hb += ob
            Pa += oa * inc
            Pb += ob * inc
        Ma += oa - ca
        Mb += ob - cb
        Ra += ca - Ra / tauR
        Rb += cb - Rb / tauR
        E += (inc - E) * aE
        out[t, 0] = Ma
        out[t, 1] = Mb
    return out


def y0_of(r):
    return np.array([min(max(float(r['initial'][o]), ST['y0_lo'][o]), ST['y0_hi'][o]) for o in OBS])


DATA = [(r, controls(r['actions']), np.column_stack([r['y'][o] for o in OBS]), y0_of(r)) for r in runs]


def pred(th, r, U, y0):
    P = simulate(th, U, y0)
    return np.column_stack([np.clip(P[:, j], 0, ST['hi'][o]) for j, o in enumerate(OBS)])


# sanity: TH0 reproduces base
r0, U0, Y0, y00 = DATA[0]
bp = le.predict(F, r0)
assert np.allclose(pred(TH0, r0, U0, y00)[:, 0], bp['adopters_a'])


def masks(r):
    t = r['t']
    w2 = np.full(r['T'], 'W2' in r['exp'])
    return {'runs': (~w2) & (t <= 1150), 'w1': (~w2) & (t > 1150), 'w1pre': (~w2) & (t > 1150) & (t <= 1225),
            'w1tail': (~w2) & (t > 1225), 'w2': w2}


def scores(th):
    acc = {}
    for r, U, Y, y0 in DATA:
        P = pred(th, r, U, y0)
        S = 1 / (1 + np.abs(P - Y) / np.array([sig[o] for o in OBS])[None, :])
        for k, m in masks(r).items():
            ok = m & ~np.isnan(S[:, 0])
            acc.setdefault(k, []).append(S[ok])
    return {k: float(np.mean(np.vstack(v))) if sum(len(x) for x in v) else float('nan') for k, v in acc.items()}


def fit(free, train_keys, th_base=TH0, x0=None, lo=None, hi=None):
    s = np.array([sig[o] for o in OBS])
    sel = []
    for r, U, Y, y0 in DATA:
        m = np.zeros(r['T'], bool)
        for k in train_keys:
            m |= masks(r)[k]
        m &= ~np.isnan(Y[:, 0])
        if m.any():
            last = int(np.nonzero(m)[0].max()) + 1
            sel.append((r, U[:last], Y[:last], y0, m[:last]))

    def resid(x):
        th = dict(th_base)
        th.update({k: math.exp(v) for k, v in zip(free, x)})
        rr = [((pred(th, r, U, y0) - Y) / s[None, :])[m].ravel() for r, U, Y, y0, m in sel]
        return np.concatenate(rr)
    x0 = np.array([math.log(v) for v in x0])
    sol = least_squares(resid, x0, bounds=(np.log(lo), np.log(hi)), max_nfev=200)
    th = dict(th_base)
    th.update({k: math.exp(v) for k, v in zip(free, sol.x)})
    return th, sol.cost


if __name__ == '__main__':
    base = scores(TH0)
    print('base', {k: round(v, 4) for k, v in base.items()})
    free = ['ta', 'tb', 'tauT']
    x0 = [0.005, TH0['tb'], TH0['tauT']]
    lo = [1e-6, 1e-6, 5.0]
    hi = [1.0, 1.0, 1000.0]
    for keys in (['runs'], ['runs', 'w1pre'], ['runs', 'w1'], ['runs', 'w1', 'w2']):
        th, cost = fit(free, keys, x0=x0, lo=lo, hi=hi)
        sc = scores(th)
        print('fit on', '+'.join(keys), {k: round(th[k], 5) for k in free},
              {k: round(sc[k] - base[k], 4) for k in sc})
    # ta only (tb,tauT held)
    for keys in (['runs'], ['runs', 'w1pre'], ['runs', 'w1']):
        th, cost = fit(['ta'], keys, x0=[0.005], lo=[1e-6], hi=[1.0])
        sc = scores(th)
        print('ta-only fit on', '+'.join(keys), round(th['ta'], 5), {k: round(sc[k] - base[k], 4) for k in sc})
