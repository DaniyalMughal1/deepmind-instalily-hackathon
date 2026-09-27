"""Credibility state (mechanism A): Cr in (0,1], Cr += -kc*s*Cr + (1-Cr)/tauC; campaign effort (L and B) scaled by Cr.
Conditional refit (kc, tauC [, sa, sb]) with other terms held at best-public; CV: time split within E103L, W1/W2."""
import math
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import DATA, TH0, ST, OBS, sig


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    ta = th.get("ta", 0.0)
    kc = th.get("kc", 0.0)
    rc = 1.0 / th.get("tauC", 100.0)
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Ha = Hb = Pa = Pb = 0.0
    Qa = [0.0] * K
    Qb = [0.0] * K
    Ra = Rb = T = E = 0.0
    Cr = 1.0
    n = len(U)
    out = np.empty((n, 2))
    half = 1.0 / pnorm
    for t in range(n):
        s, inc, br = U[t, 0], U[t, 1], U[t, 2]
        L = Cr * s * (1.0 - br)
        B = Cr * s * br
        Cr += -kc * s * Cr + (1.0 - Cr) * rc
        Cr = 0.0 if Cr < 0.0 else (1.0 if Cr > 1.0 else Cr)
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


T0.simulate = simulate
_masks0 = T0.masks


def masks(r):
    m = _masks0(r)
    t = r['t']
    e103 = np.full(r['T'], r['exp'] == 'E103L')
    m['early'] = m['runs'] & ~(e103 & (t > 700))
    m['e103late'] = m['runs'] & e103 & (t > 700)
    return m


T0.masks = masks
base = T0.scores(TH0)
print('base', {k: round(v, 4) for k, v in base.items()})
for free, x0, lo, hi in ((['kc', 'tauC'], [0.001, 100.0], [1e-6, 2.0], [0.5, 2000.0]),
                         (['kc', 'tauC', 'sa', 'sb'], [0.001, 100.0, TH0['sa'], TH0['sb']], [1e-6, 2.0, 1e-3, 1e-4], [0.5, 2000.0, 20.0, 10.0])):
    for keys in (['early'], ['runs'], ['runs', 'w1', 'w2']):
        best = None
        for kc0, tc0 in ((0.001, 100.0), (0.005, 50.0), (0.0003, 400.0)):
            th, cost = T0.fit(free, keys, x0=[kc0, tc0] + x0[2:], lo=lo, hi=hi)
            if best is None or cost < best[1]:
                best = (th, cost)
        th = best[0]
        sc = T0.scores(th)
        print(f"{','.join(free):14s} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in free}, {k: round(sc[k] - base[k], 4) for k in sc})
