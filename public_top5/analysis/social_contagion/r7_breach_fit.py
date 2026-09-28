"""R7 probe: promise-breach credibility (brief mechanism A: 'credibility ... can retain history'; 'promises accompany
waiting cohorts'). Credibility Cr in (0,1] starts at 1; promise-breach churn (ha + hb, st3's breach outflow when the
offered incentive falls below the cohort's promised level) erodes it: Cr += -kc * (ha + hb) * Cr + (1 - Cr) / tauC.
mode 'seed': campaign recruitment (sa*L, sb*L, tb*T) scaled by Cr;  mode 'conv': onboarding conversion scaled by Cr;
mode 'all': whole recruitment flows Ja, Jb scaled by Cr. kc = 0 reproduces the base exactly.
Base = R5 soc_r5_ext theta (optionally + the cand5 reconsider A: phi, tauR, da, db). Conditional refit of {kc, tauC}
(+ sa, sb); CV: fit on runs (t<=1150, no W2) -> score W1 (t>1150) and W2 fresh reset; scores at local sigma and at
public-like sigma (0.22 x local).  Usage: r7_breach_fit.py [A]"""
import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/tools')
import localeval as le

ONA = len(sys.argv) > 1 and sys.argv[1] == 'A'
F = 'models/release/top5/cand5/social_contagion/r6_reconsider_onA' if ONA else 'models/release/top5/R5/social_contagion'
M = json.loads(Path(F, 'model.json').read_text())
ST = M['structure'][1]
TH0 = dict(ST['theta'])
runs = le.load_runs('social_contagion')
sig = le.sigmas(runs)
OBS = ('adopters_a', 'adopters_b')
KPUB = 0.22


def controls(actions):
    U = np.zeros((len(actions), 3))
    for i, a in enumerate(actions):
        for j, c in enumerate(('seeding', 'incentive', 'bridge_outreach')):
            U[i, j] = float(a.get(c, 0.0))
    return U


def simulate(th, U, y0, K=3, pnorm=2.0, mode='seed'):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    u, v = float(th.get("u", 0.0)), float(th.get("v", 0.0))
    tau2, g, T2max = float(th.get("tau2", 100.0)), float(th.get("g", 1.0)), float(th.get("T2max", 1e12))
    phi = float(th.get("phi", 0.0))
    kc, rc = float(th.get("kc", 0.0)), 1.0 / float(th.get("tauC", 100.0))
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Ha = Hb = Pa = Pb = 0.0
    Qa = [0.0] * K
    Qb = [0.0] * K
    Ra = Rb = T = E = T2 = 0.0
    Cr = 1.0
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
        cs = Cr if mode == 'seed' else 1.0
        Ja = fa * (cs * sa * L + wa * Ma + xba * Mb + u * T2 * Ma / 100.0)
        Jb = fb * (cs * sb * L + wb * Mb + xab * Ma + cs * tb * T + v * T2 * Mb / 100.0)
        if mode == 'all':
            Ja *= Cr
            Jb *= Cr
        T += B - T / tauT
        T2 += s * (br ** g) - T2 / tau2
        T2 = T2 if T2 < T2max else T2max
        ra = Qa[K - 1] * rate
        rb = Qb[K - 1] * rate
        for k in range(K - 1, 0, -1):
            Qa[k] += (Qa[k - 1] - Qa[k]) * rate
            Qb[k] += (Qb[k - 1] - Qb[k]) * rate
        Qa[0] += Ja + phi * Ra / tauR - Qa[0] * rate
        Qb[0] += Jb + phi * Rb / tauR - Qb[0] * rate
        conv = k0 + k1 * inc - kE * E
        conv = 1.0 if conv > 1.0 else (0.0 if conv < 0.0 else conv)
        if mode == 'conv':
            conv *= Cr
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
        Cr += -kc * (ha + hb) * Cr + (1.0 - Cr) * rc
        Cr = 0.0 if Cr < 0.0 else (1.0 if Cr > 1.0 else Cr)
        out[t, 0] = Ma
        out[t, 1] = Mb
    return out


def y0_of(r):
    return np.array([min(max(float(r['initial'][o]), ST['y0_lo'][o]), ST['y0_hi'][o]) for o in OBS])


DATA = [(r, controls(r['actions']), np.column_stack([r['y'][o] for o in OBS]), y0_of(r)) for r in runs]


def pred(th, r, U, y0, mode='seed'):
    P = simulate(th, U, y0, mode=mode)
    return np.column_stack([np.clip(P[:, j], 0, ST['hi'][o]) for j, o in enumerate(OBS)])


r0, U0, Y0, y00 = DATA[-1]
assert np.allclose(pred(TH0, r0, U0, y00)[:, 0], le.predict(F, r0)['adopters_a'])


def masks(r):
    t = r['t']
    w2 = np.full(r['T'], 'W2' in r['exp'])
    return {'runs': (~w2) & (t <= 1150), 'w1': (~w2) & (t > 1150), 'w2': w2,
            'late': (~w2) & (t > 700)}


def scores(th, mode='seed', k=1.0):
    acc = {}
    for r, U, Y, y0 in DATA:
        P = pred(th, r, U, y0, mode)
        S = 1 / (1 + np.abs(P - Y) / (k * np.array([sig[o] for o in OBS])[None, :]))
        for key, m in masks(r).items():
            ok = m & ~np.isnan(S[:, 0])
            acc.setdefault(key, []).append(S[ok])
    return {key: float(np.mean(np.vstack(v))) for key, v in acc.items()}


def fit(free, train_keys, x0, lo, hi, mode='seed', th_base=None):
    th_base = th_base or TH0
    s = np.array([sig[o] for o in OBS])
    sel = []
    for r, U, Y, y0 in DATA:
        m = np.zeros(r['T'], bool)
        for key in train_keys:
            m |= masks(r)[key]
        m &= ~np.isnan(Y[:, 0])
        if m.any():
            last = int(np.nonzero(m)[0].max()) + 1
            sel.append((r, U[:last], Y[:last], y0, m[:last]))

    def resid(x):
        th = dict(th_base)
        th.update({kk: math.exp(vv) for kk, vv in zip(free, x)})
        # L1-ish: sqrt(|e|) residual so least squares minimises sum |e| (score is |e|-based)
        rr = [((pred(th, r, U, y0, mode) - Y) / s[None, :])[m].ravel() for r, U, Y, y0, m in sel]
        e = np.concatenate(rr)
        return np.sign(e) * np.sqrt(np.abs(e) + 1e-4)
    sol = least_squares(resid, np.log(x0), bounds=(np.log(lo), np.log(hi)), max_nfev=120)
    th = dict(th_base)
    th.update({kk: math.exp(vv) for kk, vv in zip(free, sol.x)})
    return th, sol.cost


if __name__ == '__main__':
    b1, bp = scores(TH0), scores(TH0, k=KPUB)
    print('base', F, 'local', {k: round(v, 4) for k, v in b1.items()}, 'pub', {k: round(v, 4) for k, v in bp.items()})
    for mode in ('seed', 'conv', 'all'):
        for free, x0, lo, hi in ((['kc', 'tauC'], [0.01, 60.0], [1e-5, 3.0], [1.0, 1000.0]),
                                 (['kc', 'tauC', 'sa', 'sb'], [0.01, 60.0, TH0['sa'], TH0['sb']], [1e-5, 3.0, 1e-3, 1e-4], [1.0, 1000.0, 20.0, 10.0])):
            for keys in (['runs'], ['runs', 'w1', 'w2']):
                best = None
                for kc0, tc0 in ((0.01, 60.0), (0.003, 150.0), (0.03, 25.0)):
                    th, cost = fit(free, keys, [kc0, tc0] + x0[2:], lo, hi, mode)
                    if best is None or cost < best[1]:
                        best = (th, cost)
                th = best[0]
                s1, sp = scores(th, mode), scores(th, mode, KPUB)
                print(f"{mode:4s} {','.join(free):14s} on {'+'.join(keys):11s}", {k: round(th[k], 5) for k in free},
                      'loc', {k: round(s1[k] - b1[k], 4) for k in s1}, 'pub', {k: round(sp[k] - bp[k], 4) for k in sp}, flush=True)
