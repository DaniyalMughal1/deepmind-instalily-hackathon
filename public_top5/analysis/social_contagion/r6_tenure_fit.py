"""R6 probe: member tenure (loyalty). New conversions enter a 'new' cohort that churns at d; members graduate to an
'established' cohort at rate 1/tauS and churn at rho*d (rho < 1). Initial members are new (rho = 1 reproduces st3).
Motivation: the post-campaign floor is higher after LONG campaigns (E103L t421-480 after a 300-step hold: +14 a / +10 b
under-prediction; t1006-1048 incentive hold after a 120-step campaign: +13-18 a, +12 b) than after short pulses.
Conditional refit of {rho, tauS} (+ da, db variants); CV on W1 (t>1150) and W2."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    rho, gS = th.get("rho", 1.0), 1.0 / th.get("tauS", 100.0)
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Sa = Sb = 0.0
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
        # tenure: established members Sa (subset of Ma) churn at rho*d
        na = Ma - Sa
        nb = Mb - Sb
        ca = da * (na + rho * Sa) + ha
        cb = db * (nb + rho * Sb) + hb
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
        Sa += gS * (na - da * na) - rho * da * Sa
        Sb += gS * (nb - db * nb) - rho * db * Sb
        Ma += oa - ca
        Mb += ob - cb
        Sa = min(max(Sa, 0.0), max(Ma, 0.0))
        Sb = min(max(Sb, 0.0), max(Mb, 0.0))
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
    assert abs(T0.scores(dict(TH0, rho=1.0))['runs'] - base['runs']) < 1e-9
    sets = {'rho,tauS': (['rho', 'tauS'], [0.5, 100.0], [0.05, 5.0], [1.0, 2000.0]),
            'rho,tauS,da,db,wa,wb': (['rho', 'tauS', 'da', 'db', 'wa', 'wb'],
                                     [0.5, 100.0, TH0['da'], TH0['db'], TH0['wa'], TH0['wb']],
                                     [0.05, 5.0, 1e-3, 1e-3, 1e-4, 1e-4], [1.0, 2000.0, 0.3, 0.3, 0.5, 0.5])}
    for name, (free, x0, lo, hi) in sets.items():
        for keys in (['runs'], ['runs', 'w1', 'w2']):
            th, cost = T0.fit(free, keys, x0=x0, lo=lo, hi=hi)
            sc = T0.scores(th)
            print(f"{name:22s} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in free},
                  {k: round(sc[k] - base[k], 4) for k in sc}, flush=True)
