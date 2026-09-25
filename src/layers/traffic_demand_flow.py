# Production copy of Shadow structure/r5/traffic/A/layer.py (sha256 50b93f847d5c3c41), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""Round 5 lane A (traffic): admitted-demand steady-flow submodel on the current best-public chain.

KIND traffic_demand_flow replaces flow_a and flow_b ONLY, and only on constant loaded holds that are certified
unsaturated; every other step (and both speeds everywhere) is the incumbent chain output (l2v0 + traffic_empty_gate)
unchanged. Pre-declared in predeclare.json (written before any candidate gate score).

Mechanism (vehicle conservation at a steady state; real-run evidence in a00_out.txt and the diag folder):
  * At a steady unsaturated state the network passes exactly what the ramp admits. Ramp metering scales admitted
    demand (brief), toll lowers arriving demand: total terminal flow q = ramp * D(toll).
  * D(5) = D5 from the longest constant loaded toll-5 hold (E102B t10-40: 11.96 / 12.03, split 0.499).
  * D(0) = D0 is a conservation lower bound: exits / ramp-volume over toll-0 load cycles that start from an empty
    network (admitted <= arrivals). Short runs: E101B 47.25. All runs: E103L t936 15-step cycle 61.66.
  * Linear in toll between the two anchors (pre-declared; the form is not identifiable from two points).
  * Unsaturated split 0.5 (E102B). Crossing capacity guard: q <= C_p (saturated throughput at the brief's stress
    action p, P1 t130-160, 20.16) and per route q/2 <= kappa * green share (P1 route a 7.7 at share 0.15).
  * A hold is steady once the full action has been constant for K = 25 steps (E102B: first exits +11, flat by +15).
Constants are pre-declared; D5, D0, C_p and kappa come from the fold's training rows only (closed form, no optimizer).
If any of them is not identified by the training rows the layer is disabled (returns the incumbent unchanged).
"""
import math

import numpy as np

KIND = "traffic_demand_flow"
OBS = ("flow_a", "flow_b")
BASE = "best_public_chain"

K_HOLD = 25              # steps of constant action before a loaded hold is steady (E102B: flat by +15; +10 margin)
D5_WIN = 10              # last rows of the toll-5 hold averaged for D5
CP_WIN = 30              # last rows of the longest p hold averaged for C_p and kappa (P1 t130-160)
EMPTY_WIN = 20           # rows of ramp == 0 with both flows <= EMPTY_EPS certifying an empty network (transit 11 + margin)
EMPTY_EPS = 0.05
CONST_TOL = 1e-9
TOLL_TOL = 1e-6
RAMP_EPS = 1e-9
SPLIT = 0.5
TOLL_MAX = 5.0
CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
DEFAULTS = {"K": K_HOLD, "D5_win": D5_WIN, "Cp_win": CP_WIN, "empty_win": EMPTY_WIN, "form": "linear",
            "route_guard": True, "cap_guard": True, "split_mode": "half", "mode": "replace", "clock": "all"}


def _num(v, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _matrix(st, actions):
    """n x 6 matrix of clipped controls (missing / non-numeric / non-finite -> reference action r)."""
    ctl = st.get("controls", CONTROLS)
    n = len(actions)
    A = np.empty((n, len(ctl)), float)
    for j, c in enumerate(ctl):
        lo, hi = st["bounds"][c]
        ref = min(max(float(st["ref"][c]), lo), hi)
        for i, a in enumerate(actions):
            x = _num(a.get(c) if isinstance(a, dict) else None, ref)
            A[i, j] = lo if x < lo else hi if x > hi else x
    return A


def _since_change(A, tol):
    """Steps since the last action change (a change at c: row c differs from row c-1; row 0 is a change)."""
    n = len(A)
    if n == 0:
        return np.zeros(0, int)
    chg = np.ones(n, bool)
    if n > 1:
        chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > tol, axis=1)
    idx = np.where(chg, np.arange(n), 0)
    return np.arange(n) - np.maximum.accumulate(idx)


def _demand(st, toll):
    t = np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX
    D0, D5 = float(st["D0"]), float(st["D5"])
    if st.get("form", "linear") == "exp" and D0 > 0 and D5 > 0:
        return D0 * (D5 / D0) ** t
    return np.maximum(0.0, D0 + (D5 - D0) * t)


# ------------------------------------------------------------------------------------------------ fit (training rows)
def _segments(A, rows, tol):
    """Maximal constant-action segments restricted to training rows: list of (start, end) with rows[start:end] True."""
    n = len(A)
    out, s = [], None
    for t in range(n):
        new = t == 0 or (not rows[t - 1]) or np.any(np.abs(A[t] - A[t - 1]) > tol)
        if new:
            if s is not None:
                out.append((s, t))
            s = t if rows[t] else None
        elif not rows[t]:
            if s is not None:
                out.append((s, t))
            s = None
    if s is not None:
        out.append((s, n))
    return out


def fit(sd, train, base_pred=None, **cfg):
    """Layer parameters from the training rows only. train: list of (run, mask or None); FC masks are prefixes.
    Deterministic closed form. cfg: pre-declared constant overrides (sensitivity only)."""
    meta = sd["meta"]
    ctl = tuple(meta["controls"])
    st = {"kind": KIND, **DEFAULTS, **cfg, "controls": list(ctl),
          "bounds": {c: [float(x) for x in meta["bounds"][c]] for c in ctl},
          "ref": {c: float(meta["r"][c]) for c in ctl}}
    p = np.array([min(max(float(meta["p"][c]), st["bounds"][c][0]), st["bounds"][c][1]) for c in ctl])
    iR, iT, iS = ctl.index("ramp_metering"), ctl.index("toll"), ctl.index("signal_timing")
    K, w5, wp, we = int(st["K"]), int(st["D5_win"]), int(st["Cp_win"]), int(st["empty_win"])
    d5, cp, cyc = None, None, []
    for ri, (run, m) in enumerate(train):
        n = len(run["actions"])
        rows = np.ones(n, bool) if m is None else np.asarray(m, bool)
        A = _matrix(st, run["actions"])
        fa = np.asarray(run["y"]["flow_a"], float)
        fb = np.asarray(run["y"]["flow_b"], float)
        tot = fa + fb
        ramp, toll = A[:, iR], A[:, iT]
        for s, e in _segments(A, rows, CONST_TOL):
            L = e - s
            if ramp[s] > RAMP_EPS and abs(toll[s] - TOLL_MAX) <= TOLL_TOL and L >= K and L >= w5:
                if d5 is None or L > d5[0]:
                    d5 = (L, float(tot[e - w5:e].mean() / ramp[s]), run.get("tag"), int(s), int(e))
            if np.all(np.abs(A[s] - p) <= TOLL_TOL) and L >= wp:
                if cp is None or L > cp[0]:
                    cp = (L, float(tot[e - wp:e].mean()), float(fa[e - wp:e].mean() / p[iS]), run.get("tag"), int(s), int(e))
        loaded = ramp > RAMP_EPS
        reopen = loaded & np.concatenate([[True], ~loaded[:-1]]) if n else loaded
        for t0 in np.nonzero(reopen & rows)[0]:
            fresh = not loaded[:t0].any()
            quiet = (t0 >= we and rows[t0 - we:t0].all() and not loaded[t0 - we:t0].any()
                     and np.all(fa[t0 - we:t0] <= EMPTY_EPS) and np.all(fb[t0 - we:t0] <= EMPTY_EPS))
            if not (fresh or quiet):
                continue
            nxt = np.nonzero(reopen[t0 + 1:])[0]
            t1 = t0 + 1 + int(nxt[0]) if nxt.size else n
            bad = np.nonzero(~rows[t0:t1])[0]
            if bad.size:
                t1 = t0 + int(bad[0])
            lm = loaded[t0:t1]
            if np.all(toll[t0:t1][lm] <= TOLL_TOL):
                vol = float(ramp[t0:t1].sum())
                cyc.append((float(tot[t0:t1].sum() / vol), run.get("tag"), int(t0), int(t1), round(vol, 3)))
    st["evidence"] = {"D5_hold": d5[2:] if d5 else None, "p_hold": cp[3:] if cp else None, "cycles": cyc}
    if d5 is None or cp is None or not cyc:
        st["enabled"] = False
        return st
    st["enabled"] = True
    st["D5"] = d5[1]
    st["D0_lb"] = max(c[0] for c in cyc)
    st["D0"] = max(st["D0_lb"], st["D5"])
    st["C_p"], st["kappa"] = cp[1], cp[2]
    return st


# ------------------------------------------------------------------------------------------------ apply (numpy + math)
def qualifying(st, A):
    """(mask, q) of qualifying steps for a clipped action matrix A (n x 6)."""
    ctl = st.get("controls", list(CONTROLS))
    ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
    q = ramp * _demand(st, toll)
    if st.get("clock", "all") == "demand":
        since = _since_change(A[:, [ctl.index("ramp_metering"), ctl.index("toll")]], CONST_TOL)
    else:
        since = _since_change(A, CONST_TOL)
    m = (ramp > RAMP_EPS) & (since >= int(st.get("K", K_HOLD)))
    if st.get("cap_guard", True):
        m &= q <= float(st["C_p"])
    if st.get("route_guard", True):
        m &= 0.5 * q <= float(st["kappa"]) * np.minimum(sig, 1.0 - sig)
    return m, q


def apply(st, actions, initial, out):
    """Copy of out with flow_a / flow_b replaced on qualifying steps. Never raises; finite written values."""
    res = dict(out)
    try:
        if not st.get("enabled", False):
            return res
        acts = list(actions) if actions is not None else []
        n = len(acts)
        if n == 0:
            return res
        A = _matrix(st, acts)
        m, q = qualifying(st, A)
        m &= np.isfinite(q) & (q >= 0.0)
        if not m.any():
            return res
        new = {}
        for o in OBS:
            base = np.asarray(out[o], float)
            if base.shape != (n,):
                return dict(out)
            if st.get("split_mode", "half") == "signal":
                ctl = st.get("controls", list(CONTROLS))
                sig = A[:, ctl.index("signal_timing")]
                share = sig if o == "flow_a" else 1.0 - sig
            else:
                share = SPLIT
            val = share * q
            if st.get("mode", "replace") == "floor":
                val = np.maximum(base, val)
            new[o] = np.where(m, val, base)
        if all(np.all(np.isfinite(v[m])) for v in new.values()):
            res.update(new)
    except Exception:
        return dict(out)
    return res
