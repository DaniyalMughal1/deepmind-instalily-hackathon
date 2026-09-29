"""R7/R8 probe: source-split onboarding pipelines (brief: 'Relationship-led, incentive-led and deliberative audiences mix
differently'; 'compare incentive before versus after recruitment').  Recruits enter one of two pipelines by source:
campaign (sa*L, sb*L, tb*T: seeded / introduced) and relationship (word of mouth wa*M, xba*M, bridge WOM u*T2*M).
Both use st3's staged onboarding; conversion = k0 + k1c*inc - kE*E for campaign cohorts and k0 + k1w*inc - kE*E for
relationship cohorts.  k1c = k1w = k1 reproduces the R5 base exactly.  Out-of-run CV: fit on E103L t<=1150 only ->
score the other runs (E101A/B incentive-only-before-recruitment, E102A/B, P1, W2) and E103L t>1150.
Usage: r8_srcconv_fit.py [folder]"""
import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, 'public_top5/tools')
import localeval as le

F = sys.argv[1] if len(sys.argv) > 1 else 'models/release/top5/R5/social_contagion'
M = json.loads(Path(F, 'model.json').read_text())
ST = M['structure'][-1]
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


def simulate(th, U, y0, K=3, pnorm=2.0):
    Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
    wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
    u, v = float(th.get("u", 0.0)), float(th.get("v", 0.0))
    tau2, g, T2max = float(th.get("tau2", 100.0)), float(th.get("g", 1.0)), float(th.get("T2max", 1e12))
    phi = float(th.get("phi", 0.0))
    rate = min(1.0, K / th["W"])
    k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
    k1c = float(th.get("k1c", k1))
    k1w = float(th.get("k1w", k1))
    k0w = float(th.get("k0w", k0))
    dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
    Ma, Mb = float(y0[0]), float(y0[1])
    Ha = Hb = Pa = Pb = 0.0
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
        Jca = fa * sa * L
        Jcb = fb * (sb * L + tb * T)
        Jwa = fa * (wa * Ma + xba * Mb + u * T2 * Ma / 100.0)
        Jwb = fb * (wb * Mb + xab * Ma + v * T2 * Mb / 100.0)
        T += B - T / tauT
        T2 += s * (br ** g) - T2 / tau2
        T2 = T2 if T2 < T2max else T2max
        rca, rcb, rwa, rwb = Ca[K - 1] * rate, Cb[K - 1] * rate, Wa[K - 1] * rate, Wb[K - 1] * rate
        for k in range(K - 1, 0, -1):
            Ca[k] += (Ca[k - 1] - Ca[k]) * rate
            Cb[k] += (Cb[k - 1] - Cb[k]) * rate
            Wa[k] += (Wa[k - 1] - Wa[k]) * rate
            Wb[k] += (Wb[k - 1] - Wb[k]) * rate
        Ca[0] += Jca - Ca[0] * rate
        Cb[0] += Jcb - Cb[0] * rate
        Wa[0] += Jwa + phi * Ra / tauR - Wa[0] * rate
        Wb[0] += Jwb + phi * Rb / tauR - Wb[0] * rate
        cc = k0 + k1c * inc - kE * E
        cc = 1.0 if cc > 1.0 else (0.0 if cc < 0.0 else cc)
        cw = k0w + k1w * inc - kE * E
        cw = 1.0 if cw > 1.0 else (0.0 if cw < 0.0 else cw)
        oa = rca * cc + rwa * cw
        ob = rcb * cc + rwb * cw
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


def pred(th, U, y0):
    P = simulate(th, U, y0)
    return np.column_stack([np.clip(P[:, j], 0, ST['hi'][o]) for j, o in enumerate(OBS)])


for r0, U0, Y0, y00 in DATA:
    assert np.allclose(pred(TH0, U0, y00)[:, 0], le.predict(F, r0)['adopters_a']), r0['exp']


def masks(r):
    t = r['t']
    L = r['exp'] == 'E103L'
    return {'train': np.full(r['T'], L) & (t <= 1150), 'late': np.full(r['T'], L) & (t > 1150),
            'other': np.full(r['T'], not L), 'e101': np.full(r['T'], r['exp'].startswith('E101')),
            'all': np.ones(r['T'], bool)}


def scores(th, k=1.0):
    acc = {}
    for r, U, Y, y0 in DATA:
        P = pred(th, U, y0)
        S = 1 / (1 + np.abs(P - Y) / (k * np.array([sig[o] for o in OBS])[None, :]))
        for key, m in masks(r).items():
            ok = m & ~np.isnan(S[:, 0])
            acc.setdefault(key, []).append(S[ok])
    return {key: float(np.mean(np.vstack(v))) for key, v in acc.items()}


def fit(free, train_keys, x0, lo, hi, th_base=None):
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
            sel.append((U[:last], Y[:last], y0, m[:last]))

    def resid(x):
        th = dict(th_base)
        th.update({kk: math.exp(vv) for kk, vv in zip(free, x)})
        e = np.concatenate([((pred(th, U, y0) - Y) / s[None, :])[m].ravel() for U, Y, y0, m in sel])
        return np.sign(e) * np.sqrt(np.abs(e) + 1e-4)
    sol = least_squares(resid, np.log(x0), bounds=(np.log(lo), np.log(hi)), max_nfev=150)
    th = dict(th_base)
    th.update({kk: math.exp(vv) for kk, vv in zip(free, sol.x)})
    return th, sol.cost


if __name__ == '__main__':
    b1, bp = scores(TH0), scores(TH0, KPUB)
    print('base', F, 'local', {k: round(v, 4) for k, v in b1.items()}, 'pub', {k: round(v, 4) for k, v in bp.items()})
    k1 = TH0['k1']
    for free, x0, lo, hi in ((['k1w'], [k1 * 0.3], [1e-5], [2.0]),
                             (['k1w', 'k1c'], [k1 * 0.3, k1], [1e-5, 1e-5], [2.0, 2.0]),
                             (['k1w', 'k0w'], [k1 * 0.3, TH0['k0']], [1e-5, 0.05], [2.0, 1.0])):
        for keys in (['train'], ['all']):
            th, cost = fit(free, keys, x0, lo, hi)
            s1, sp = scores(th), scores(th, KPUB)
            print(f"{','.join(free):10s} on {'+'.join(keys):6s}", {k: round(th[k], 5) for k in free},
                  'loc', {k: round(s1[k] - b1[k], 4) for k in s1}, 'pub', {k: round(sp[k] - bp[k], 4) for k in sp}, flush=True)
    for k1w in (0.0, 0.1, 0.2, 0.3):
        th = dict(TH0, k1w=k1w)
        s1, sp = scores(th), scores(th, KPUB)
        print(f"grid k1w={k1w}", 'loc', {k: round(s1[k] - b1[k], 4) for k in s1}, 'pub', {k: round(sp[k] - bp[k], 4) for k in sp}, flush=True)
