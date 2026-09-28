"""R4 probe: onboarding shares a workforce with existing members. Onboarding stage rate = min(1, K/W) / (1 + (Ma+Mb)/Mw)
(Mw -> inf reproduces st3). Conditional refit of {Mw, W} (+ sa, sb variants) on runs (t<=1150, no W2); out-of-sample
W1 (t>1150) and W2 at public-like sigma (0.22 x local)."""
import math
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0
from r4_refit_probe import scores


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    rate0 = min(1.0, K / th["W"])
    Mw = th.get("Mw", 1e12)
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
        rate = rate0 / (1.0 + (Ma + Mb) / Mw)
        L = s * (1.0 - br)
        B = s * br
        fa = max(1.0 - (Ma + sum(Qa) + Ra) / Na, 0.0)
        fb = max(1.0 - (Mb + sum(Qb) + Rb) / Nb, 0.0)
        Ja = fa * (sa * L + wa * Ma + xba * Mb)
        Jb = fb * (sb * L + wb * Mb + xab * Ma + tb * T)
        T += B - T / tauT
        ra = Qa[K - 1] * rate
        rb = Qb[K - 1] * rate
        for k in range(K - 1, 0, -1):
            Qa[k] += (Qa[k - 1] - Qa[k]) * rate
            Qb[k] += (Qb[k - 1] - Qb[k]) * rate
        Qa[0] += Ja - Qa[0] * rate
        Qb[0] += Jb - Qb[0] * rate
        conv = min(max(k0 + k1 * inc - kE * E, 0.0), 1.0)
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
if __name__ == '__main__':
    base = scores(TH0)
    print('base', {k: round(v, 4) for k, v in base.items() if k in ('runs', 'w1', 'w1pre', 'w1tail', 'w2')})
    for free, x0, lo, hi in ((['Mw', 'W'], [300.0, TH0['W']], [10.0, 1.0], [1e7, 60.0]),
                             (['Mw', 'W', 'sa', 'sb'], [300.0, TH0['W'], TH0['sa'], TH0['sb']], [10.0, 1.0, 1e-3, 1e-4], [1e7, 60.0, 20.0, 10.0]),
                             (['Mw', 'W', 'wa', 'wb'], [300.0, TH0['W'], TH0['wa'], TH0['wb']], [10.0, 1.0, 1e-4, 1e-4], [1e7, 60.0, 0.5, 0.5])):
        for keys in (['runs'], ['runs', 'w1', 'w2']):
            th, cost = T0.fit(free, keys, x0=x0, lo=lo, hi=hi)
            sc = scores(th)
            print(f"{','.join(free):14s} fit {'+'.join(keys):12s}", {k: round(th[k], 4) for k in free},
                  {k: round(sc[k] - base[k], 4) for k in ('runs', 'w1', 'w1pre', 'w1tail', 'w2')})
