"""R5 probe: a second relationship stock T2 built by bridge effort with a bridge-share exponent g (T2 += s*br**g - T2/tau2)
that recruits BOTH communities (Ja += fa*u*T2*m_a, Jb += fb*v*T2*m_b; form 'add': m = 1, form 'wom': m = M_same/100,
ties amplifying word of mouth). The st3 b-channel (tb*T) is untouched. Conditional refit of {u, v, tau2, g}; CV:
train runs+W1 -> W2, train runs+W2 -> W1. Scores at local sigma (tiefit.scores)."""
import math
import sys
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0

FORM = {'f': 'add'}


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    u, v, tau2, g = th.get("u", 0.0), th.get("v", 0.0), th.get("tau2", 50.0), th.get("g", 1.0)
    wom = FORM['f'] == 'wom'
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Ha = Hb = Pa = Pb = 0.0
    Qa = [0.0] * K
    Qb = [0.0] * K
    Ra = Rb = T = E = T2 = 0.0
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
        xa = u * T2 * (Ma / 100.0 if wom else 1.0)
        xb = v * T2 * (Mb / 100.0 if wom else 1.0)
        Ja = fa * (sa * L + wa * Ma + xba * Mb + xa)
        Jb = fb * (sb * L + wb * Mb + xab * Ma + tb * T + xb)
        T += B - T / tauT
        T2 += s * (br ** g) - T2 / tau2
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
if __name__ == '__main__':
    base = T0.scores(TH0)
    print('base', {k: round(v, 4) for k, v in base.items()}, flush=True)
    for form in sys.argv[1:] or ['add', 'wom']:
        FORM['f'] = form
        for gfix in (1.0, 3.0, None):
            free = ['u', 'v', 'tau2'] + (['g'] if gfix is None else [])
            x0 = [0.002, 0.002, 40.0] + ([2.0] if gfix is None else [])
            lo = [1e-7, 1e-7, 3.0] + ([1.0] if gfix is None else [])
            hi = [1.0, 1.0, 1000.0] + ([12.0] if gfix is None else [])
            thb = dict(TH0, g=gfix if gfix is not None else 1.0)
            for keys in (['runs', 'w1'], ['runs', 'w2'], ['runs', 'w1', 'w2']):
                th, cost = T0.fit(free, keys, th_base=thb, x0=x0, lo=lo, hi=hi)
                sc = T0.scores(th)
                print(f"{form:4s} g={gfix} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in ('u', 'v', 'tau2', 'g')},
                      {k: round(sc[k] - base[k], 4) for k in sc}, flush=True)
