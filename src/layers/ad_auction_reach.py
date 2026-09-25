# Production copy of Shadow structure/r4/ad_auction/scout/layer.py (sha256 ac9027d502db9596), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""Round-4 structure layer for ad_auction on the CURRENT best-public chain (st1 = L1 l1v0 + auction_capkill).

KIND ad_auction_reach. OBS = ("spend",). Everything else is the incumbent output, byte-identical.

Mechanism (reach / exposure depletion of nested audience segments + the auction spend identity):
    spend_t = min(budget_cap_t, D_t),   D_t = win_t * p(bid_t) * Opp_t
    p(bid)  = 1 - exp(-bid / beta)                         price per won auction rises with bid and saturates
    Opp_t   = sum_i m_i cov_i(breadth_t) A_i,t              reachable fresh audience inside the targeted breadth
    m_i     = c (x_hi^g - x_lo^g)                           fresh mass of nested segment bin i (19 bins, edges
                                                            0, 0.10, 0.15, ..., 1.00)
    cov_i   = clip((b - x_lo) / (x_hi - x_lo), 0, 1)
    A_i,t+1 = clip(A_i,t (1 - min(kappa weff_t, 1) cov_i) + (1 - A_i,t) / tau, 0, 1)
    weff_t  = spend_t / (p Opp_t)                           pacing-throttled share of auctions won
    A = 1 at reset (the reset reading is y0-independent: fresh audience).
win_t is the chain's own win_rate output (st1: 0 at bid 0). bid <= 0 or budget_cap <= 0 gives spend 0, so the st1
identities (spend <= cap, bid 0 kill) are preserved exactly.
Fit (training rows only): least squares of spend/sigma with the OBSERVED win as driver (spend = win x price x reach is
an identity between observed quantities), 5 parameters (c, g, beta, kappa, tau), 3 fixed starts, deterministic.
"""
import math

import numpy as np

KIND = "ad_auction_reach"
OBS = ("spend",)
BASE = "best_public_chain"
CONTROLS = ("bid", "budget_cap", "targeting_breadth")

EDGES = [0.0] + [round(0.10 + 0.05 * k, 4) for k in range(19)]          # 0, 0.10, ..., 1.00 (19 bins)
PAR_NAMES = ("c", "g", "beta", "kappa", "tau")
LB = (1.0, 0.3, 0.1, 0.0, 2.0)
UB = (5000.0, 3.0, 10.0, 5.0, 500.0)
STARTS = ((372.35, 1.17, 1.0, 0.3, 25.0), (300.0, 1.0, 1.0, 0.1, 50.0), (400.0, 1.5, 0.7, 0.5, 15.0))
MAX_NFEV = 400


# ------------------------------------------------------------------ apply side (numpy + math only)
def _num(v, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _control(st, actions, c):
    lo, hi = st["bounds"][c]
    ref = st["ref"][c]
    vals = []
    for a in actions:
        try:
            v = a.get(c)
        except AttributeError:
            v = None
        vals.append(min(max(_num(v, ref), lo), hi))
    return np.array(vals, dtype=float)


def _masses(edges, c, g):
    e = np.asarray(edges, dtype=float) ** g
    return c * (e[1:] - e[:-1])


def reach_path(par, win, bid, cap, br, edges=EDGES):
    """Spend path of the reach-depletion law for driver win (observed when fitting, chain output at runtime)."""
    c, g, beta, kappa, tau = (float(v) for v in par)
    edges = np.asarray(edges, dtype=float)
    lo, width = edges[:-1], edges[1:] - edges[:-1]
    m = _masses(edges, c, g)
    A = np.ones(len(m))
    rec = 1.0 / tau
    n = len(win)
    out = np.zeros(n)
    for t in range(n):
        cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
        mc = m * cov
        opp = float(np.dot(mc, A))
        pr = 1.0 - math.exp(-bid[t] / beta) if bid[t] > 0.0 else 0.0
        w = win[t]
        w = 0.0 if not (w > 0.0) else min(w, 1.0)
        po = pr * opp
        s = min(max(cap[t], 0.0), w * po)
        out[t] = s
        weff = s / po if po > 1e-12 else 0.0
        A = np.clip(A * (1.0 - min(kappa * weff, 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
    return out


def apply(st, actions, initial, out):
    """Copy of out with spend replaced by the reach-depletion path driven by out['win_rate']. Never raises: on any
    problem the incumbent output is returned unchanged."""
    res = dict(out)
    try:
        n = len(actions)
        if n == 0 or "win_rate" not in out or "spend" not in out:
            return res
        win = np.asarray(out["win_rate"], dtype=float)
        if len(win) != n:
            return res
        win = np.where(np.isfinite(win), win, 0.0)
        bid = _control(st, actions, "bid")
        cap = _control(st, actions, "budget_cap")
        br = _control(st, actions, "targeting_breadth")
        par = [float(st["par"][k]) for k in PAR_NAMES]
        if not all(math.isfinite(v) for v in par) or par[4] <= 0 or par[0] <= 0:
            return res
        s = reach_path(par, win, bid, cap, br, st.get("edges", EDGES))
        s = np.minimum(np.maximum(s, 0.0), np.maximum(cap, 0.0))
        if len(s) == n and np.all(np.isfinite(s)):
            res["spend"] = s
    except Exception:
        return dict(out)
    return res


# ------------------------------------------------------------------ fit side (scipy allowed)
def _rows(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)


def _meta_block(sd):
    m = sd["meta"]
    return {"bounds": {c: list(m["bounds"][c]) for c in CONTROLS}, "ref": {c: m["r"][c] for c in CONTROLS}}


def _training_arrays(sd, train, st, driver=None):
    data = []
    for run, mask in train:
        rows = _rows(run, mask)
        if not rows.any():
            continue
        last = int(np.nonzero(rows)[0].max()) + 1
        acts = run["actions"][:last]
        if driver is None:
            w = np.clip(np.nan_to_num(np.asarray(run["y"]["win_rate"], float)[:last]), 0.0, 1.0)
        else:
            w = np.asarray(driver(run)["win_rate"], float)[:last]
        data.append((w, _control(st, acts, "bid"), _control(st, acts, "budget_cap"),
                     _control(st, acts, "targeting_breadth"), np.asarray(run["y"]["spend"], float)[:last], rows[:last]))
    return data


def fit(sd, train, base_pred=None, edges=EDGES, starts=STARTS, ub=UB, beta_fixed=None, driver=None):
    """JSON-serializable params from the training rows only. base_pred is not used by the primary variant (the fit is
    driven by observed win); driver= (sensitivity only) replaces the observed win by a model's win."""
    from scipy.optimize import least_squares
    st = {"kind": KIND, **_meta_block(sd), "edges": list(edges)}
    sig = float(sd["sigma"]["spend"])
    data = _training_arrays(sd, train, st, driver)

    def unpack(x):
        x = list(x)
        if beta_fixed is not None:
            x = x[:2] + [beta_fixed] + x[2:]
        return x

    def res(x):
        p = unpack(x)
        return np.concatenate([((reach_path(p, w, b, c, br, edges) - s) / sig)[rows] for w, b, c, br, s, rows in data])

    lb, hb = list(LB), list(ub)
    if beta_fixed is not None:
        lb, hb = lb[:2] + lb[3:], hb[:2] + hb[3:]
    best = None
    for x0 in starts:
        x0 = list(x0)
        if beta_fixed is not None:
            x0 = x0[:2] + x0[3:]
        x0 = [min(max(v, l), h) for v, l, h in zip(x0, lb, hb)]
        r = least_squares(res, x0, bounds=(lb, hb), x_scale="jac", max_nfev=MAX_NFEV)
        if best is None or r.cost < best.cost:
            best = r
    p = unpack(best.x)
    st["par"] = {k: float(v) for k, v in zip(PAR_NAMES, p)}
    st["fit_cost"] = float(best.cost)
    st["n_rows"] = int(sum(int(rows.sum()) for *_, rows in data))
    return st
