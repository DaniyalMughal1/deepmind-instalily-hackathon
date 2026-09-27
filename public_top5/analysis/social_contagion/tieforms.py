"""Alternative tie->a forms. form 'add': ta*T; 'mult': ta*T*Mb/100 (ties carry cross-community word of mouth);
'multb': ta*T*Mb/100 for a and tb*T*Ma/100 replacing tb*T for b. CV: train runs+W1 -> W2; train runs+W2 -> W1."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0, ST, OBS

FORM = {'f': 'add'}
_src = open('public_top5/analysis/social_contagion/tiefit.py').read()
ns = {}


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    ta = th.get("ta", 0.0)
    f = FORM['f']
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
        if f == 'add':
            tia, tib = ta * T, tb * T
        elif f == 'mult':
            tia, tib = ta * T * Mb / 100.0, tb * T
        else:
            tia, tib = ta * T * Mb / 100.0, tb * T * Ma / 100.0
        Ja = fa * (sa * L + wa * Ma + xba * Mb + tia)
        Jb = fb * (sb * L + wb * Mb + xab * Ma + tib)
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
base = T0.scores(TH0)
print('base', {k: round(v, 4) for k, v in base.items()})
for form in ('add', 'mult', 'multb'):
    FORM['f'] = form
    tb0 = TH0['tb'] if form != 'multb' else TH0['tb'] * 100 / 60
    for keys in (['runs', 'w1'], ['runs', 'w2'], ['runs', 'w1', 'w2']):
        th, cost = T0.fit(['ta', 'tb', 'tauT'], keys, x0=[0.003, tb0, TH0['tauT']], lo=[1e-6, 1e-6, 5.0], hi=[1.0, 1.0, 1000.0])
        sc = T0.scores(th)
        print(f"{form:6s} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in ('ta', 'tb', 'tauT')}, {k: round(sc[k] - base[k], 4) for k in sc})
