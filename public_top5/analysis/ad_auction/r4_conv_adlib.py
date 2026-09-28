"""R4 conversions funnel: shared helpers (reach-law replica on a given spend path -> per-bin impressions; public-like sigma)."""
"""Shared helpers: reach-law replica driven by a given spend path -> per-bin impressions."""
import sys, json, math
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le
M = json.loads(open('models/release/top5/R3/ad_auction/model.json').read())
RS = [s for s in M['structure'] if s['kind'] == 'ad_auction_reach'][0]
PAR = [RS['par'][k] for k in ('c', 'g', 'beta', 'kappa', 'tau')]
EDGES = np.array(RS['edges'], float)
LO, WID = EDGES[:-1], EDGES[1:] - EDGES[:-1]
MID = (EDGES[:-1] + EDGES[1:]) / 2

def ctrl(actions):
    b = np.array([min(max(float(a.get('bid', 1.5)), 0), 5) for a in actions])
    c = np.array([min(max(float(a.get('budget_cap', 20)), 0), 100) for a in actions])
    br = np.array([min(max(float(a.get('targeting_breadth', .55)), .1), 1) for a in actions])
    return b, c, br

def bin_imps(spend, actions, par=PAR):
    """Given the spend path, replicate reach-law A state; return imps per bin (T x nb), pr, opp."""
    c, g, beta, kappa, tau = par
    e = EDGES ** g
    m = c * (e[1:] - e[:-1])
    A = np.ones(len(m)); rec = 1.0 / tau
    b, cap, br = ctrl(actions)
    T = len(actions)
    out = np.zeros((T, len(m))); PR = np.zeros(T); OPP = np.zeros(T); AS = np.zeros((T, len(m)))
    for t in range(T):
        cov = np.clip((br[t] - LO) / WID, 0, 1)
        mc = m * cov * A
        opp = float(mc.sum())
        pr = 1 - math.exp(-b[t] / beta) if b[t] > 0 else 0.0
        po = pr * opp
        s = max(float(spend[t]), 0.0) if b[t] > 0 else 0.0
        s = min(s, cap[t]) if po > 0 else 0.0
        weff = min(s / po, 1.0) if po > 1e-12 else 0.0
        imp = s / pr if pr > 0 else 0.0
        if opp > 0:
            out[t] = imp * mc / opp
        PR[t] = pr; OPP[t] = opp; AS[t] = A
        A = np.clip(A * (1 - min(kappa * weff, 1) * cov) + (1 - A) * rec, 0, 1)
    return out, PR, OPP, AS

RUNS = le.load_runs('ad_auction')
SIG = le.sigmas(RUNS)
PUBK = 0.2844
PSIG = {k: v * PUBK for k, v in SIG.items()}
