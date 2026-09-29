"""R9 (social_contagion lane): generalized source-split simulator on the R8 soc_r8_srcconv code path.

Campaign recruits (sa*L, sb*L, tb*T) convert at k0c + k1c*inc - kEc*E; relationship recruits convert at
k0 + k1*inc - kE*E (defaults k0c = k0, kEc = kE, k1c = k1).  Optional promise-breach credibility Cr (kc, tauC; the soc_r8_srcconv
option) scales campaign recruitment.  Optional dHc: promise-breach churn rate of
campaign-sourced incentive holders (sub-stock of H; pooled promise level P/H kept).  Optional campaign-member churn split: campaign converts
join a separate member stock Mc that churns at dc (default da/db, i.e. no split); the observable is Ma = Mw + Mc.
With every optional parameter at its default the output is bit-for-bit soc_r8_srcconv (checked in __main__ against
the R8 folder on every local run).  Library: simulate(th, U, y0), DATA (local runs), scores(th, k), masks(r).
Usage: r9_srcx_sim.py   (parity check only)"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402

F = 'models/release/top5/R8/social_contagion'
M = json.loads(Path(F, 'model.json').read_text())
ST = M['structure'][-1]
TH0 = dict(ST['theta'])
OBS = ('adopters_a', 'adopters_b')
HI = np.array([ST['hi'][o] for o in OBS])


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    u, v = float(th.get("u", 0.0)), float(th.get("v", 0.0))
    tau2, g, T2max = float(th.get("tau2", 100.0)), float(th.get("g", 1.0)), float(th.get("T2max", 1e12))
    phi = float(th.get("phi", 0.0))
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    k1c = float(th.get("k1c", k1))
    k0c = float(th.get("k0c", k0))
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    kEc = float(th.get("kEc", kE))
    kc, rc = float(th.get("kc", 0.0)), 1.0 / float(th.get("tauC", 10.0))
    Cr = 1.0
    split = "dca" in th or "dcb" in th
    dca, dcb = float(th.get("dca", da)), float(th.get("dcb", db))
    Ma, Mb = float(y0[0]), float(y0[1])
    Mca = Mcb = 0.0
    Ha = Hb = Pa = Pb = 0.0
    dHc = float(th.get("dHc", dH))
    Hca = Hcb = 0.0
    Ca = [0.0] * K
    Cb = [0.0] * K
    Wa = [0.0] * K
    Wb = [0.0] * K
    Ra = Rb = T = E = T2 = 0.0
    n = len(U)
    out = np.empty((n, 2))
    half = 1.0 / pnorm
    for t in range(n):
        s, inc, br = U[t, 0], U[t, 1], U[t, 2]
        L = s * (1.0 - br)
        B = s * br
        fa = 1.0 - (Ma + sum(Ca) + sum(Wa) + Ra) / Na
        fb = 1.0 - (Mb + sum(Cb) + sum(Wb) + Rb) / Nb
        fa = fa if fa > 0.0 else 0.0
        fb = fb if fb > 0.0 else 0.0
        Jca = fa * Cr * sa * L
        Jcb = fb * Cr * (sb * L + tb * T)
        Jwa = fa * (wa * Ma + xba * Mb + u * T2 * Ma / 100.0)
        Jwb = fb * (wb * Mb + xab * Ma + v * T2 * Mb / 100.0)
        T += B - T / tauT
        T2 += s * (br ** g) - T2 / tau2
        T2 = T2 if T2 < T2max else T2max
        rca, rcb = Ca[K - 1] * rate, Cb[K - 1] * rate
        rwa, rwb = Wa[K - 1] * rate, Wb[K - 1] * rate
        for k in range(K - 1, 0, -1):
            Ca[k] += (Ca[k - 1] - Ca[k]) * rate
            Cb[k] += (Cb[k - 1] - Cb[k]) * rate
            Wa[k] += (Wa[k - 1] - Wa[k]) * rate
            Wb[k] += (Wb[k - 1] - Wb[k]) * rate
        Ca[0] += Jca - Ca[0] * rate
        Cb[0] += Jcb - Cb[0] * rate
        Wa[0] += Jwa + phi * Ra / tauR - Wa[0] * rate
        Wb[0] += Jwb + phi * Rb / tauR - Wb[0] * rate
        cc = k0c + k1c * inc - kEc * E
        cc = 1.0 if cc > 1.0 else (0.0 if cc < 0.0 else cc)
        cw = k0 + k1 * inc - kE * E
        cw = 1.0 if cw > 1.0 else (0.0 if cw < 0.0 else cw)
        oca, ocb = rca * cc, rcb * cc
        oa = oca + rwa * cw
        ob = ocb + rwb * cw
        pa = Pa / Ha if Ha > 1e-9 else 0.0
        pb = Pb / Hb if Hb > 1e-9 else 0.0
        ga = pa - inc
        gb = pb - inc
        if dHc != dH:
            ha = (dH * (Ha - Hca) + dHc * Hca) * half * ga if ga > 0.0 else 0.0
            hb = (dH * (Hb - Hcb) + dHc * Hcb) * half * gb if gb > 0.0 else 0.0
            hca = dHc * Hca * half * ga if ga > 0.0 else 0.0
            hcb = dHc * Hcb * half * gb if gb > 0.0 else 0.0
            Hca += -(da * Hca + hca) + (oca if inc > 0.0 else 0.0)
            Hcb += -(db * Hcb + hcb) + (ocb if inc > 0.0 else 0.0)
        else:
            ha = dH * Ha * half * ga if ga > 0.0 else 0.0
            hb = dH * Hb * half * gb if gb > 0.0 else 0.0
        if split:
            ca = da * (Ma - Mca) + dca * Mca + ha
            cb = db * (Mb - Mcb) + dcb * Mcb + hb
            Mca += oca - dca * Mca - (ha * Mca / Ma if Ma > 1e-9 else 0.0)
            Mcb += ocb - dcb * Mcb - (hb * Mcb / Mb if Mb > 1e-9 else 0.0)
            Mca = Mca if Mca > 0.0 else 0.0
            Mcb = Mcb if Mcb > 0.0 else 0.0
        else:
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
        if split:
            Mca = Mca if Mca < Ma else Ma
            Mcb = Mcb if Mcb < Mb else Mb
        Ra += ca - Ra / tauR
        Rb += cb - Rb / tauR
        E += (inc - E) * aE
        if kc > 0.0:
            Cr += -kc * (ha + hb) * Cr + (1.0 - Cr) * rc
            Cr = 0.0 if Cr < 0.0 else (1.0 if Cr > 1.0 else Cr)
        out[t, 0] = Ma
        out[t, 1] = Mb
    return out


def controls(actions):
    U = np.zeros((len(actions), 3))
    for i, a in enumerate(actions):
        for j, c in enumerate(('seeding', 'incentive', 'bridge_outreach')):
            U[i, j] = float(a.get(c, 0.0))
    return U


def y0_clip(y):
    return np.array([min(max(float(y[j]), ST['y0_lo'][o]), ST['y0_hi'][o]) for j, o in enumerate(OBS)])


def pred(th, U, y0):
    return np.clip(simulate(th, U, y0), 0.0, HI[None, :])


runs = le.load_runs('social_contagion')
sig = le.sigmas(runs)
SIG = np.array([sig[o] for o in OBS])
DATA = [(r, controls(r['actions']), np.column_stack([r['y'][o] for o in OBS]), y0_clip([r['initial'][o] for o in OBS]))
        for r in runs]


def masks(r):
    t, L = r['t'], r['exp'] == 'E103L'
    return {'train': np.full(r['T'], L) & (t <= 1150), 'late': np.full(r['T'], L) & (t > 1150),
            'e101': np.full(r['T'], r['exp'].startswith('E101')), 'p1': np.full(r['T'], r['exp'] == 'P1'),
            'noinc': np.full(r['T'], r['exp'].startswith('E102') or r['exp'].startswith('W2')),
            'other': np.full(r['T'], not L), 'all': np.ones(r['T'], bool)}


def scores(th, k=1.0):
    acc = {}
    for r, U, Y, y0 in DATA:
        P = pred(th, U, y0)
        S = 1 / (1 + np.abs(P - Y) / (k * SIG[None, :]))
        for key, m in masks(r).items():
            ok = m & ~np.isnan(S[:, 0])
            acc.setdefault(key, []).append(S[ok])
    return {key: float(np.mean(np.vstack(v))) for key, v in acc.items() if sum(len(x) for x in v)}


if __name__ == '__main__':
    worst = 0.0
    for r, U, Y, y0 in DATA:
        ref = le.predict(F, r)
        P = pred(TH0, U, y0)
        worst = max(worst, max(float(np.max(np.abs(P[:, j] - ref[o]))) for j, o in enumerate(OBS)))
    print('parity vs R8 folder max|d|', worst)
    th = dict(TH0, dca=TH0['da'], dcb=TH0['db'])
    worst = max(float(np.max(np.abs(pred(th, U, y0) - pred(TH0, U, y0)))) for r, U, Y, y0 in DATA)
    print('parity split(dc=d) vs no split max|d|', worst)
    Fb = 'models/release/top5/cand8/social_contagion/r9_breach_onA'
    thb = dict(json.loads(Path(Fb, 'model.json').read_text())['structure'][-1]['theta'])
    worst = 0.0
    for r, U, Y, y0 in DATA:
        ref = le.predict(Fb, r)
        worst = max(worst, max(float(np.max(np.abs(pred(thb, U, y0)[:, j] - ref[o]))) for j, o in enumerate(OBS)))
    print('parity (kc, tauC) vs cand8 r9_breach_onA max|d|', worst)
