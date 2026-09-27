"""Tie recruitment with a deliberation delay: introductions ta*T (a) and tb*T (b) pass through a K2-stage Erlang
deliberation chain of mean D before entering the onboarding queue (gated by the pool fraction at exit)."""
import math
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import DATA, TH0, ST, OBS, sig, masks, le

K2 = 3


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    ta = th.get("ta", 0.0)
    D = th.get("D", 0.0)
    rd = min(1.0, K2 / D) if D > 0 else 1.0
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Ha = Hb = Pa = Pb = 0.0
    Qa = [0.0] * K
    Qb = [0.0] * K
    Ga = [0.0] * K2
    Gb = [0.0] * K2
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
        if D > 0:
            ga_out = Ga[K2 - 1] * rd
            gb_out = Gb[K2 - 1] * rd
            for k in range(K2 - 1, 0, -1):
                Ga[k] += (Ga[k - 1] - Ga[k]) * rd
                Gb[k] += (Gb[k - 1] - Gb[k]) * rd
            Ga[0] += ta * T - Ga[0] * rd
            Gb[0] += tb * T - Gb[0] * rd
        else:
            ga_out = ta * T
            gb_out = tb * T
        Ja = fa * (sa * L + wa * Ma + xba * Mb + ga_out)
        Jb = fb * (sb * L + wb * Mb + xab * Ma + gb_out)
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


def pred(th, r, U, y0):
    P = simulate(th, U, y0)
    return np.column_stack([np.clip(P[:, j], 0, ST['hi'][o]) for j, o in enumerate(OBS)])


T0.simulate = simulate  # scores()/fit() in tiefit call pred -> simulate; rebind
T0.pred = pred
assert np.allclose(pred(TH0, *[DATA[0][i] for i in (0, 1, 3)])[:, 0], T0.le.predict(T0.F, DATA[0][0])['adopters_a'])

if __name__ == '__main__':
    base = T0.scores(TH0)
    print('base', {k: round(v, 4) for k, v in base.items()})
    free = ['ta', 'tb', 'tauT', 'D']
    x0 = [0.003, TH0['tb'], TH0['tauT'], 20.0]
    lo = [1e-6, 1e-6, 5.0, 1.0]
    hi = [1.0, 1.0, 1000.0, 200.0]
    for keys in (['runs'], ['runs', 'w1pre'], ['runs', 'w1'], ['runs', 'w2'], ['runs', 'w1', 'w2']):
        best = None
        for d0 in (10.0, 30.0, 60.0):
            th, cost = T0.fit(free, keys, x0=[0.003, TH0['tb'], TH0['tauT'], d0], lo=lo, hi=hi)
            if best is None or cost < best[1]:
                best = (th, cost)
        th = best[0]
        sc = T0.scores(th)
        print('fit on', '+'.join(keys), {k: round(th[k], 5) for k in free}, {k: round(sc[k] - base[k], 4) for k in sc})
