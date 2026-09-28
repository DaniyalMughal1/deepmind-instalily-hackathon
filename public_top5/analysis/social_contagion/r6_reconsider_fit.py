"""R6 probe: disappointed former members reconsider. A fraction phi of the refractory outflow R/tauR re-enters the
onboarding queue directly (the rest returns to the susceptible pool, as in st3; phi = 0 reproduces st3). Motivation:
post-campaign troughs under r are shallower than st3 (P1 t300-350 +6..+11 a; E103L t440-480 +5..+14 a, +4..+10 b;
t630-690 +2..+6 a). Conditional refit of {phi} (+ tauR); CV on W1 (t>1150) and W2."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    ta = th.get("ta", 0.0)
    phi = th.get("phi", 0.0)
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
        Qa[0] += Ja + phi * Ra / tauR - Qa[0] * rate
        Qb[0] += Jb + phi * Rb / tauR - Qb[0] * rate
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
if __name__ == '__main__':
    base = T0.scores(TH0)
    print('base', {k: round(v, 4) for k, v in base.items()}, flush=True)
    for free, x0, lo, hi in ((['phi'], [0.2], [1e-4], [1.0]), (['phi', 'tauR'], [0.2, TH0['tauR']], [1e-4, 2.0], [1.0, 1000.0]),
                             (['phi', 'tauR', 'da', 'db'], [0.2, TH0['tauR'], TH0['da'], TH0['db']], [1e-4, 2.0, 1e-3, 1e-3], [1.0, 1000.0, 0.3, 0.3])):
        for keys in (['runs'], ['runs', 'w1', 'w2']):
            th, cost = T0.fit(free, keys, x0=x0, lo=lo, hi=hi)
            sc = T0.scores(th)
            print(f"{','.join(free):18s} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in free},
                  {k: round(sc[k] - base[k], 4) for k in sc}, flush=True)
