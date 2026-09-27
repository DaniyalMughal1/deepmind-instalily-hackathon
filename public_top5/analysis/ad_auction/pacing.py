"""Budget-pacing throttle analysis: when the reach layer's spend binds at budget_cap, does truth win_rate (and
conversions) fall toward the effective win s/po?  win_new = w * f**g, f = min(1, cap / (w * po))."""
import math
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le

F = 'models/release/best_public/ad_auction'
runs = le.load_runs('ad_auction')
sig = le.sigmas(runs)
mod = le.load(F)
import json
from pathlib import Path
M = json.loads(Path(F, 'model.json').read_text())
RS = [s for s in M['structure'] if s['kind'] == 'ad_auction_reach'][0]


def ctrl(actions, c, ref, lo, hi):
    return np.array([min(max(float(a.get(c, ref)), lo), hi) for a in actions])


def reach_po(par, win, bid, cap, br, edges):
    c, g, beta, kappa, tau = par
    edges = np.asarray(edges, float)
    lo, width = edges[:-1], edges[1:] - edges[:-1]
    e = edges ** g
    m = c * (e[1:] - e[:-1])
    A = np.ones(len(m))
    rec = 1 / tau
    n = len(win)
    S, PO = np.zeros(n), np.zeros(n)
    for t in range(n):
        cov = np.clip((br[t] - lo) / width, 0, 1)
        opp = float(np.dot(m * cov, A))
        pr = 1 - math.exp(-bid[t] / beta) if bid[t] > 0 else 0.0
        w = win[t]
        w = 0.0 if not (w > 0) else min(w, 1.0)
        po = pr * opp
        s = min(max(cap[t], 0), w * po)
        S[t], PO[t] = s, po
        weff = s / po if po > 1e-12 else 0.0
        A = np.clip(A * (1 - min(kappa * weff, 1) * cov) + (1 - A) * rec, 0, 1)
    return S, PO


PAR = [RS['par'][k] for k in ('c', 'g', 'beta', 'kappa', 'tau')]
rows = []
for r in runs:
    p = le.predict(F, r)
    A = r['actions']
    bid = ctrl(A, 'bid', 1.5, 0, 5)
    cap = ctrl(A, 'budget_cap', 20, 0, 100)
    br = ctrl(A, 'targeting_breadth', .55, .1, 1)
    S, PO = reach_po(PAR, p['win_rate'], bid, cap, br, RS['edges'])
    w = p['win_rate']
    with np.errstate(all='ignore'):
        f = np.where((w > 0) & (PO > 1e-12), np.minimum(1.0, cap / np.maximum(w * PO, 1e-12)), 1.0)
    rows.append(dict(run=r, p=p, f=f, S=S, PO=PO, bid=bid, cap=cap, br=br))
    assert np.allclose(S, p['spend']), (r['exp'], np.abs(S - p['spend']).max())

print('spend replica ok')
# regime summary
for R in rows:
    r = R['run']
    b = R['f'] < 0.999
    print(r['exp'], 'binding rows', int(b.sum()), 'of', r['T'], 'late binding', int((b & (r['t'] > 1150)).sum()))


def score(gw, gc=0.0, lag=0, obs=('win_rate', 'conversions'), sel=None):
    tot = {o: [] for o in obs}
    for R in rows:
        r = R['run']
        f = R['f']
        m = np.ones(r['T'], bool) if sel is None else sel(R)
        for o in obs:
            y = R['p'][o].copy()
            if o == 'win_rate':
                y = y * f ** gw
            if o == 'conversions' and gc:
                y = y * f ** gc
            s = 1 / (1 + np.abs(y - r['y'][o]) / sig[o])
            ok = ~np.isnan(s) & m
            tot[o].append(s[ok])
    return {o: float(np.mean(np.concatenate(v))) for o, v in tot.items()}, sum(len(x) for x in tot[obs[0]])


for name, sel in (('all', None), ('late', lambda R: R['run']['t'] > 1150), ('binding', lambda R: R['f'] < 0.999),
                  ('E102S', lambda R: np.full(R['run']['T'], R['run']['exp'] == 'E102S')),
                  ('E103L', lambda R: np.full(R['run']['T'], R['run']['exp'] == 'E103L'))):
    base, n = score(0, sel=sel)
    print(f'--- {name} n={n} base win {base["win_rate"]:.4f} conv {base["conversions"]:.4f}')
    for g in (0.25, 0.5, 0.75, 1.0):
        s, _ = score(g, sel=sel)
        print(f'   win g={g}: {s["win_rate"]-base["win_rate"]:+.4f}', end='')
    print()
    for g in (0.25, 0.5, 0.75, 1.0):
        s, _ = score(0, gc=g, sel=sel)
        print(f'   conv g={g}: {s["conversions"]-base["conversions"]:+.4f}', end='')
    print()
