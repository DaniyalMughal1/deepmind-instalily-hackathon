"""R4 win-rival probe: auction win from per-audience rival pressure R_i (a shared pool of rival capital that leaves the
bins we target and returns when we leave): R_i relaxes to R_eq_i = (1 - lam cov_i) / norm (norm keeps sum m_i R_eq_i =
sum m_i when cons=1) with time constant tau, from R_i = 1 at reset. Bin win w_i = wmax (1 - exp(-(bid / (s R_i))^k)),
total win = sum share_i w_i x exp(-gam (br - .55)), then the frozen pacing throttle (f from the reach law driven by this
win, win x f^g). Spend untouched. Fit on rows where R3's f >= 0.999 (non-binding); scored at public-like sigma."""
import copy
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, 'public_top5/tools')
import localeval as le  # noqa: E402

F = 'models/release/top5/R3/ad_auction'
M0 = json.loads(Path(F, 'model.json').read_text())
RS = M0['structure'][1]
PAR = [RS['par'][k] for k in ('c', 'g', 'beta', 'kappa', 'tau')]
EDGES = np.array(RS['edges'], float)
LO, WID = EDGES[:-1], EDGES[1:] - EDGES[:-1]
EE = EDGES ** PAR[1]
MASS = PAR[0] * (EE[1:] - EE[:-1])
mod = le.load(F)
runs = le.load_runs('ad_auction')
sig = le.sigmas(runs)
SW = sig['win_rate'] * 0.2844
PN = ['wmax', 's', 'k', 'gam', 'lam', 'tau', 'tau_up']


def fc(r, g):
    M = copy.deepcopy(M0)
    M['structure'][2]['gamma'] = g
    return mod.forecast(M, r['actions'], dict(r['initial']))


def reach_state(spend, actions):
    c, g, beta, kappa, tau = PAR
    A = np.ones(len(MASS)); rec = 1 / tau
    T = len(actions)
    share = np.zeros((T, len(MASS))); covs = np.zeros((T, len(MASS)))
    po_arr = np.zeros(T)
    for t, a in enumerate(actions):
        b, cap, br = a['bid'], a['budget_cap'], a['targeting_breadth']
        cov = np.clip((br - LO) / WID, 0, 1)
        mc = MASS * cov * A; opp = mc.sum()
        pr = 1 - math.exp(-b / beta) if b > 0 else 0.0
        s = min(max(spend[t], 0), cap) if b > 0 else 0.0
        po = pr * opp
        weff = min(s / po, 1) if po > 1e-12 else 0.0
        share[t] = mc / opp if opp > 0 else 0; covs[t] = cov; po_arr[t] = po
        A = np.clip(A * (1 - min(kappa * weff, 1) * cov) + (1 - A) * rec, 0, 1)
    return share, covs, po_arr


def throttle_f(win, actions):
    """Same as the frozen ad_pacing_throttle: reach law re-run driven by win."""
    c, g, beta, kappa, tau = PAR
    A = np.ones(len(MASS)); rec = 1 / tau
    f = np.ones(len(win))
    for t, a in enumerate(actions):
        b, cap, br = a['bid'], a['budget_cap'], a['targeting_breadth']
        cov = np.clip((br - LO) / WID, 0, 1)
        opp = float(np.dot(MASS * cov, A))
        pr = 1 - math.exp(-b / beta) if b > 0 else 0.0
        w = min(max(win[t], 0), 1)
        po = pr * opp
        s = min(max(cap, 0), w * po)
        if w * po > 1e-12:
            f[t] = min(1, s / (w * po))
        weff = s / po if po > 1e-12 else 0
        A = np.clip(A * (1 - min(kappa * weff, 1) * cov) + (1 - A) * rec, 0, 1)
    return f


def rival_win(p, actions, share, covs, cons=True):
    wmax, s, k, gam, lam, tau, tau_up = p
    T = len(actions)
    R = np.ones(len(MASS)); out = np.zeros(T)
    for t, a in enumerate(actions):
        b, br = a['bid'], a['targeting_breadth']
        if b > 0:
            wb = wmax * (1 - np.exp(-(b / (s * np.maximum(R, 1e-3))) ** k))
            out[t] = float(np.dot(share[t], wb)) * math.exp(-gam * (br - 0.55))
        tgt = covs[t] if b > 0 else np.zeros(len(MASS))
        Req = 1 - lam * tgt
        if cons:
            Req = Req * MASS.sum() / float(np.dot(MASS, Req))
        rate = np.where(Req < R, 1 / tau, 1 / tau_up)
        R = R + (Req - R) * rate
    return out


D = []
for r in runs:
    p3 = fc(r, 0.6)
    w0 = fc(r, 0.0)['win_rate']
    fR3 = np.where(w0 > 1e-9, fc(r, 1.0)['win_rate'] / np.maximum(w0, 1e-9), 1.0)
    share, covs, po = reach_state(p3['spend'], r['actions'])
    D.append({'r': r, 'share': share, 'covs': covs, 'fR3': np.clip(fR3, 0, 1), 'base': p3['win_rate']})


def resid(p, sel, cons):
    out = []
    for d in D:
        r = d['r']; y = r['y']['win_rate']
        b = np.array([a['bid'] for a in r['actions']])
        m = sel(r) & (d['fR3'] >= 0.999) & (b > 0) & ~np.isnan(y)
        w = rival_win(p, r['actions'], d['share'], d['covs'], cons)
        out.append((w[m] - y[m]) / SW)
    return np.concatenate(out)


def score(p, cons, g=0.6):
    res = {}
    for d in D:
        r = d['r']; y = r['y']['win_rate']; ok = ~np.isnan(y)
        w = rival_win(p, r['actions'], d['share'], d['covs'], cons)
        f = throttle_f(w, r['actions'])
        new = w * f ** g
        sb = 1 / (1 + np.abs(d['base'] - y)[ok] / SW); sn = 1 / (1 + np.abs(new - y)[ok] / SW)
        res[r['exp']] = (sb.mean(), sn.mean())
        if r['exp'] == 'E103L':
            L = r['t'][ok] > 1150
            res['late'] = (sb[L].mean(), sn[L].mean())
    allb = np.mean([v[0] for k, v in res.items() if k != 'late'])
    return res


X0 = [0.62, 2.4, 1.3, 0.37, 0.3, 20.0, 60.0]
LB = [0.2, 0.3, 0.3, -3, 0.0, 1.0, 1.0]
UB = [1.0, 20, 5, 5, 0.95, 500, 2000]


def fit(sel, cons, x0=X0):
    sol = least_squares(lambda p: resid(p, sel, cons), x0, bounds=(LB, UB), loss='soft_l1', f_scale=1.0,
                        x_scale=[0.05, 0.3, 0.1, 0.1, 0.05, 5, 20])
    return sol.x


if __name__ == '__main__':
    allsel = lambda r: np.ones(r['T'], bool)
    early = lambda r: (r['t'] <= 1150) if r['exp'] == 'E103L' else np.ones(r['T'], bool)
    cons = sys.argv[1] == 'cons'
    pe = fit(early, cons)
    print('cons', cons, 'early-fit', dict(zip(PN, np.round(pe, 4).tolist())))
    for g in (0.6, 1.0):
        res = score(pe, cons, g)
        print(' g', g, {k: f"{v[0]:.4f}->{v[1]:.4f} ({v[1]-v[0]:+.4f})" for k, v in res.items()})
    pa = fit(allsel, cons, pe)
    print('cons', cons, 'all-fit', dict(zip(PN, np.round(pa, 4).tolist())))
    for g in (0.6, 1.0):
        res = score(pa, cons, g)
        print(' g', g, {k: f"{v[0]:.4f}->{v[1]:.4f} ({v[1]-v[0]:+.4f})" for k, v in res.items()})
    np.save(f'/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/winrival_{sys.argv[1]}.npy', pa)
    for ex in ('E102S', 'E101A', 'E101B', 'P1'):
        p = fit(lambda r, ex=ex: early(r) & (r['exp'] != ex), cons, pe)
        res = score(p, cons)
        print(' LORO', ex, f"{res[ex][0]:.4f}->{res[ex][1]:.4f} ({res[ex][1]-res[ex][0]:+.4f})")
