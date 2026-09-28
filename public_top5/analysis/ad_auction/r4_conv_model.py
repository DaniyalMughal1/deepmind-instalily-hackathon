"""Conversions model v2: price exponent, prep, convertible pool, kernel pipeline, saturating fulfillment."""
import sys, time, json
sys.path.insert(0, 'public_top5/analysis/ad_auction')
from r4_conv_adlib import *
from scipy.optimize import least_squares
from scipy.signal import lfilter
NB = len(MID)
KN = np.array([2, 3, 5, 8, 11, 14, 17, 20, 24, 28, 33, 40, 48])
DMAX = 49
PN = ['e0', 'a', 'u', 'alpha', 'delta', 'F', 'b', 'hs', 'bp', 'kc', 'tc']
NAMES = PN + [f'h{k}' for k in KN]
c_, g_ = PAR[0], PAR[1]
_e = EDGES ** g_
MASS = c_ * (_e[1:] - _e[:-1])
def kernel(hk):
    d = np.arange(DMAX)
    h = np.interp(d, KN, np.abs(hk), left=0, right=0)
    h[d < 2] = 0
    return h / max(h.sum(), 1e-12)
def gm(theta, run, detail=False):
    e0, a, u, alpha, delta, F, b, hs, bp, kc, tc = theta[:11]
    h = kernel(theta[11:])
    s, bid, share, xexp = run['s'], run['bid'], run['share'], run['xexp']
    price = np.where(bid > 0, 1 - np.exp(-bid / bp), 1.0)
    imp = np.where(bid > 0, s / price, 0.0)
    bi = imp[:, None] * share
    eff = e0 * np.exp(-a * MID)
    T = len(s)
    P = np.zeros(NB); C = np.ones(NB); starts = np.zeros((T, NB))
    rec = 1.0 / tc
    for t in range(T):
        st = bi[t] * eff * (u + (1 - u) * P) * C
        starts[t] = st
        P = np.clip(P + alpha * xexp[t] * (1 - P) - delta * P, 0, 1)
        C = np.clip(C - kc * st / MASS + (1 - C) * rec, 0, 1)
    ready = np.zeros_like(starts)
    for i in range(NB):
        ready[:, i] = lfilter(h, [1.0], starts[:, i])
    w = np.exp(b * MID)
    out = np.zeros(T); back = np.zeros(NB)
    for t in range(T):
        q = back + ready[t]
        work = float(q @ w)
        if work <= 1e-12:
            back = q; continue
        served = min(work, F * work / (work + hs))
        phi = served / work
        out[t] = phi * q.sum(); back = (1 - phi) * q
    return out
def prep_data(spend_source='obs', folder='models/release/top5/R3/ad_auction'):
    D = []
    for r in RUNS:
        sp = np.nan_to_num(r['y']['spend']) if spend_source == 'obs' else le.predict(folder, r)['spend']
        bi, PR, OPP, AS = bin_imps(sp, r['actions'])
        b, cap, br = ctrl(r['actions'])
        cov = np.clip((br[:, None] - LO[None, :]) / WID[None, :], 0, 1)
        mc = MASS[None, :] * cov * AS
        opp = mc.sum(1)
        share = np.where(opp[:, None] > 0, mc / np.maximum(opp[:, None], 1e-12), 0)
        s = np.array([min(max(v, 0), c) if bb > 0 else 0.0 for v, c, bb in zip(sp, cap, b)])
        weff = np.where(PR * OPP > 1e-12, s / np.maximum(PR * OPP, 1e-12), 0)
        D.append({'r': r, 's': s, 'bid': b, 'share': share, 'xexp': weff[:, None] * cov * AS})
    return D
def resid(theta, D, sel=None):
    res = []
    for run in D:
        r = run['r']; p = gm(theta, run)
        y = r['y']['conversions']; ok = ~np.isnan(y)
        if sel is not None: ok &= sel(r)
        res.append((p - y)[ok])
    return np.concatenate(res)
def report(theta, D, tag, quiet=False):
    allsc = []; late = None
    if not quiet: print(f"== {tag}", json.dumps({k: round(float(v), 4) for k, v in zip(NAMES, theta)}))
    out = {}
    for run in D:
        r = run['r']; p = gm(theta, run)
        y = r['y']['conversions']; ok = ~np.isnan(y)
        e = (p - y)[ok]; sc = 1 / (1 + np.abs(e) / PSIG['conversions']); allsc.append(sc)
        out[r['exp']] = sc.mean()
        s = f"  {r['exp']:6s} mae {np.mean(np.abs(e)):.3f} pub {sc.mean():.4f}"
        if r['exp'] == 'E103L':
            L = r['t'][ok] > 1150; late = sc[L].mean(); out['late'] = late; out['early'] = sc[~L].mean()
            s += f" | late mae {np.mean(np.abs(e[L])):.3f} pub {sc[L].mean():.4f} | early pub {sc[~L].mean():.4f}"
        if not quiet: print(s)
    out['pooled'] = np.mean(np.concatenate(allsc))
    if not quiet: print('  pooled pub', round(out['pooled'], 4))
    return out
TH0 = np.array([0.2, 0.5, 0.5, 0.5, 0.01, 12.0, 0.5, 2.0, 1.514, 0.0, 70.0] + [0.5, 1, 1, 1, 1, 1, .8, .5, .3, .25, .2, .1, .02])
LOB = [0.01, -5, 0.0, 0.0, 0.0, 2, -3, 0.0, 0.2, 0.0, 2.0] + [0] * len(KN)
HIB = [3, 8, 1.0, 50, 1.0, 300, 6, 300, 20, 50, 1000] + [5] * len(KN)
XS = [0.05, 0.5, 0.1, 0.2, 0.01, 2, 0.3, 1, 0.3, 0.5, 20] + [0.2] * len(KN)
def fit(D, th0=TH0, fixed=None, nfev=400, sel=None):
    fixed = fixed or {}
    free = [i for i in range(len(th0)) if NAMES[i] not in fixed]
    base = np.array(th0, float)
    for k, v in fixed.items(): base[NAMES.index(k)] = v
    def f(z):
        th = base.copy(); th[free] = z
        return resid(th, D, sel)
    z0 = np.clip(base[free], np.array(LOB)[free] + 1e-9, np.array(HIB)[free] - 1e-9)
    res = least_squares(f, z0, bounds=(np.array(LOB)[free], np.array(HIB)[free]), loss='soft_l1', f_scale=0.15,
                        max_nfev=nfev, x_scale=np.array(XS)[free])
    th = base.copy(); th[free] = res.x
    return th, res
EARLY = lambda r: (r['t'] <= 1150) if r['exp'] == 'E103L' else np.ones(r['T'], bool)
if __name__ == '__main__':
    variant = sys.argv[1]
    D = prep_data('obs'); DP = prep_data('pred')
    fixed = {}
    if variant == 'noC': fixed = {'kc': 0.0, 'tc': 70.0}
    if variant == 'noCP': fixed = {'kc': 0.0, 'tc': 70.0, 'bp': 1.5144049816902407}
    if variant == 'noP': fixed = {'bp': 1.5144049816902407}
    t0 = time.time()
    th, res = fit(D, fixed=fixed, sel=EARLY)
    print(variant, 'time', round(time.time() - t0, 1), res.status, res.nfev)
    report(th, D, variant + ' fit-early eval obs')
    report(th, DP, variant + ' fit-early eval PRED')
    np.save(f'/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/theta_gm2_{variant}.npy', th)
