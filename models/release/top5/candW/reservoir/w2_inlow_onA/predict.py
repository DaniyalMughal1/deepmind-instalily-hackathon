"""L2 v0 forecaster + structure add-on layer (rung st1). Base: the l2v0 runtime deployed in best_public, unchanged.
L2 forecaster (open-loop filter bank + ridge readout). Self-contained: numpy + scipy only.

Rung L2 of the approved ladder. v0 is fitted on the r->p->r pilot only, where every control moves
together, so the driving input is the scalar corridor coordinate
    lam(t) = mean over controls of (u_c - r_c) / (p_c - r_c)        (0 = recovery action r, 1 = pulse p)
Features: exponential filters of lam (state starts at r), reset-transient decays exp(-t/tau), optional
periodic terms (only where diagnosed), and a few filter products. Filter features are clipped to their
training range, so the output stays bounded for any schedule. Any failure falls back to persistence.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

try:
    from scipy.signal import lfilter
except Exception:  # scipy missing: pure-numpy loop below
    lfilter = None
try:
    from threadpoolctl import threadpool_limits
    _TPL = threadpool_limits(limits=1)
except Exception:
    _TPL = None

_T0 = time.monotonic()
_MODEL = None
FILTER_TAUS = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0)
RESET_TAUS = (3.0, 10.0, 30.0, 100.0)
PAIRS = ((0, 0), (0, 3), (2, 2), (2, 4), (3, 3), (4, 4), (1, 5), (5, 5))


def corridor_coordinate(actions, controls, r, p):
    lam = np.zeros(len(actions))
    moving = [c for c in controls if abs(p[c] - r[c]) > 1e-12]
    for c in moving:
        u = np.array([float(a.get(c, r[c])) if a.get(c) is not None else r[c] for a in actions])
        lam += (u - r[c]) / (p[c] - r[c])
    return lam / max(1, len(moving))


def ema(x, tau, x0=0.0):
    a = 1.0 / tau
    if lfilter is not None:
        y, _ = lfilter([a], [1.0, -(1.0 - a)], x, zi=[(1.0 - a) * x0])
        return y
    y, prev = np.empty(len(x)), x0
    for i, v in enumerate(x):
        prev = a * v + (1.0 - a) * prev
        y[i] = prev
    return y


def features(lam, period=None, filt_clip=None):
    """Design matrix (no intercept). Returns X and the raw (pre-clip) filter matrix."""
    n = len(lam)
    t = np.arange(1, n + 1, dtype=float)
    filt = np.column_stack([ema(lam, tau, 0.0) for tau in FILTER_TAUS])
    raw = filt.copy()
    if filt_clip is not None:
        filt = np.clip(filt, filt_clip[0], filt_clip[1])
    cols = [filt]
    cols.append(np.column_stack([np.exp(-t / tau) for tau in RESET_TAUS]))
    if period:
        cols.append(np.column_stack([f(2 * math.pi * k * t / period) for k in (1, 2) for f in (np.sin, np.cos)]))
    cols.append(np.column_stack([filt[:, i] * filt[:, j] for i, j in PAIRS]))
    return np.column_stack(cols), raw


def forecast(model, actions, initial=None):
    lam = corridor_coordinate(actions, model["controls"], model["r"], model["p"])
    X, _ = features(lam, model.get("period"), (np.array(model["filt_min"]), np.array(model["filt_max"])))
    out = {}
    for o, m in model["obs"].items():
        Z = (X[:, m["cols"]] - np.array(m["mu"])) / np.array(m["sd"])
        y = m["intercept"] + Z @ np.array(m["beta"])
        out[o] = np.clip(y, m["lo"], m["hi"])
    return structure(model, actions, initial, out)


def _persistence(initial, n):
    row = {}
    for k, v in initial.items():
        try:
            x = float(v)
        except (TypeError, ValueError):
            x = 0.0
        row[k] = x if math.isfinite(x) else 0.0
    return [dict(row) for _ in range(n)]


def predict(initial, interventions, context):
    n = len(interventions)
    try:
        global _MODEL
        if _MODEL is None:
            _MODEL = json.loads(Path(__file__).with_name("model.json").read_text())
        model = _MODEL
        if set(model["obs"]) != set(initial) or time.monotonic() - _T0 > 1000:
            return _persistence(initial, n)
        with np.errstate(all="ignore"):
            pred = forecast(model, interventions, initial)
        names = list(initial)
        cols = [pred[k] for k in names]
        if any(len(c) != n or not np.all(np.isfinite(c)) for c in cols):
            return _persistence(initial, n)
        arr = np.column_stack(cols) if n else np.zeros((0, len(names)))
        return [dict(zip(names, map(float, row))) for row in arr]
    except Exception:
        return _persistence(initial, n)


# ------------------------------------------------------------------ structure add-ons (plan §6, rung st1)
# Mechanism layers applied after the base model (fitted on training rows only by src/structure.py). A layer replaces
# only the observables it names; every other observable is the base model's output, unchanged.
#   reservoir_sf     inflow  = reset-locked river clock + start-up transient set by the initial level
#                    level   = leaky volume balance with bank storage and a spill cap
#                    outflow = min(release + irrigation, capacity(level)) + spill
#   market_depth     depth   = first-order stock relaxing toward T0 - B (tax/tax_p)^k + c_ir ir/ir_p from the reset
#                              reading, plus a reset bump g (s/tau) exp(1 - s/tau), s = 1..n; the reading and
#                              the output are clipped to the training envelope
#   auction_capkill  spend  <= budget_cap (per-tick budget); bid == 0 -> win_rate = spend = 0 in the same step
# If a layer fails or returns a non-finite value, the base outputs are kept.
def _num(v, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _control(st, actions, c):
    lo, hi = st["bounds"][c]
    ref = st["ref"][c]
    return np.array([min(max(_num(a.get(c), ref), lo), hi) for a in actions], dtype=float)


def _clock(st, n, L0):
    t = np.arange(1, n + 1, dtype=float)
    w = 2.0 * math.pi * t / st["P"]
    b, a = st["b"], st["a"]
    return b[0] + b[1] * np.sin(w) + b[2] * np.cos(w) + (a[0] + a[1] * L0) * 0.5 ** (t - 1)


def _reservoir_path(c, k, tauG, goff, cap0, cap1, Lcap, req, inflow, L0):
    n = len(req)
    L, G = float(L0), float(L0) + goff
    level, outflow = np.empty(n), np.empty(n)
    for i in range(n):
        deliv = max(0.0, min(req[i], cap0 + cap1 * (L - 800.0)))
        Ln = L + inflow[i] - deliv - c * L - k * (L - G)
        G += (L - G) / tauG
        spill = max(0.0, Ln - Lcap)
        L = min(max(Ln - spill, 0.0), Lcap)
        level[i], outflow[i] = L, deliv + spill
    return level, outflow


def _reservoir_level0(st, initial):
    return min(max(_num(initial.get("level"), st["L0_default"]), 0.0), st["Lcap"])


def _reservoir_sf(st, actions, initial, out):
    L0 = _reservoir_level0(st, initial)
    inflow = _clock(st, len(actions), L0)
    req = _control(st, actions, "release_rate") + _control(st, actions, "irrigation_allocation")
    level, outflow = _reservoir_path(st["c"], st["k"], st["tauG"], st["goff"], st["cap0"], st["cap1"], st["Lcap"],
                                     req, inflow, L0)
    out.update(level=level, inflow=inflow, outflow=outflow)
    return out


def _depth_target(st, ir, tax):
    return st["T0"] - st["B"] * np.clip(tax / st["tax_p"], 0.0, None) ** st["k"] + st["c_ir"] * ir / st["ir_p"]


def _depth_path(a, T, d0):
    y, d = np.empty(len(T)), float(d0)
    for i, v in enumerate(T):
        d = a * d + (1.0 - a) * v
        y[i] = d
    return y


def _depth_bump(g, tau, n):
    s = np.arange(1, n + 1, dtype=float)
    return g * (s / tau) * np.exp(1.0 - s / tau)


def _market_depth(st, actions, initial, out):
    T = _depth_target(st, _control(st, actions, "interest_rate"), _control(st, actions, "transaction_tax"))
    d0 = min(max(_num(initial.get("depth"), st["T0"]), st["lo"]), st["hi"])      # training envelope (plan §6.3)
    depth = _depth_path(st["a"], T, d0) + _depth_bump(st["bump_g"], st["bump_tau"], len(T))
    out["depth"] = np.clip(depth, st["lo"], st["hi"])
    return out


def _auction_capkill(st, actions, initial, out):
    bid, cap = _control(st, actions, "bid"), _control(st, actions, "budget_cap")
    kill = bid <= 0.0
    out["spend"] = np.where(kill, 0.0, np.minimum(np.maximum(out["spend"], 0.0), cap))
    out["win_rate"] = np.where(kill, 0.0, out["win_rate"])
    return out


_LAYERS = {"reservoir_sf": _reservoir_sf, "market_depth": _market_depth, "auction_capkill": _auction_capkill}


def structure(model, actions, initial, out):
    st = model.get("structure")
    if not st:
        return out
    try:
        new = _LAYERS[st["kind"]](st, actions, initial or {}, dict(out))
        n = len(actions)
        if all(len(v) == n and np.all(np.isfinite(v)) for v in new.values()):
            return new
    except Exception:
        pass
    return out


def structure(model, actions, initial, out):
    st = model.get("structure")
    if not st:
        return out
    n = len(actions)
    for layer in (st if isinstance(st, list) else [st]):
        try:
            new = _LAYERS[layer["kind"]](layer, actions, initial or {}, dict(out))
            if all(len(v) == n and np.all(np.isfinite(v)) for v in new.values()):
                out = new
        except Exception:
            pass
    return out


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH candidate layer (res_crest)
# At-cap equilibrium. Where the reservoir_sf level sits on its fitted spill cap Lcap (937.55), the reservoir is
# spilling and the observed level is dL higher (the crest is ~941: 543 steady at-cap rows in P1 and E103L average
# +3.4 above Lcap with noise sd ~4.5, flat in time since cap entry, request and spill rate). Optional dO shifts the
# at-cap outflow (extra losses at full pool). Every other row and observable is unchanged.
def _res_crest(st, actions, initial, out):
    lv = np.asarray(out["level"], dtype=float)
    at = np.abs(lv - float(st["Lcap"])) <= float(st.get("tol", 1e-6))
    out["level"] = np.where(at, lv + float(st["dL"]), lv)
    d_o = float(st.get("dO", 0.0))
    if d_o != 0.0:
        of = np.asarray(out["outflow"], dtype=float)
        out["outflow"] = np.where(at, np.maximum(of + d_o, 0.0), of)
    return out


_LAYERS["res_crest"] = _res_crest


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 candidate layer (res_qaer)
# Low-aeration outlet-quality loss. Aeration drives oxygen transfer and mixing; sustained low aeration lowers outlet
# quality below the corridor readout. Memory X = EMA_tau(aeration) starts at the reference aeration (1.0) on every
# reset (fixed reference profile), and quality drops by g * max(0, th - X). Fitted on t <= 1150 rows only
# (E103L t 1086-1150 under aeration 0.09); out-of-sample support: the E103L continuation t > 1150 (pulse at aeration 0,
# then recovery at 0.5). Every other observable is unchanged.
def _res_qaer(st, actions, initial, out):
    ref = float(st.get("ref", 1.0))
    aer = np.array([min(max(_num(a.get("aeration"), ref), 0.0), 1.0) for a in actions], dtype=float)
    mem = ema(aer, float(st["tau"]), ref)
    q = np.asarray(out["quality"], dtype=float) - float(st["g"]) * np.maximum(0.0, float(st["th"]) - mem)
    out["quality"] = np.clip(q, float(st.get("lo", 0.0)), float(st.get("hi", 1.0)))
    return out


_LAYERS["res_qaer"] = _res_qaer



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 candidate layer (res_qstart_r7)
# Outlet-quality reset start-up keyed to the initial quality reading q0. The readout's reset transient was fitted on
# P1 alone (q0 0.796); fresh resets with higher readings start higher (t=1 truth 0.853-0.915 for q0 0.827-0.906) and
# relax within ~6 steps, with a small slow component (~0.005, ~200 steps). x = clip(q0 - qref, xlo, xhi), s = step
# index from the reset (0 = first forecast step). quality += (a1 + b1 x) exp(-s/t1) + (a2 + b2 x) exp(-s/t2).
# Fit: 6 reset runs, first 300 steps; leave-one-run-out gain positive on every run. Other observables unchanged.
def _res_qstart_r7(st, actions, initial, out):
    n = len(actions)
    qref = float(st["qref"])
    x = min(max(_num(initial.get("quality"), qref) - qref, float(st["xlo"])), float(st["xhi"]))
    s = np.arange(n, dtype=float)
    add = (float(st["a1"]) + float(st["b1"]) * x) * np.exp(-s / float(st["t1"]))
    add = add + (float(st["a2"]) + float(st["b2"]) * x) * np.exp(-s / float(st["t2"]))
    q = np.asarray(out["quality"], dtype=float) + add
    out["quality"] = np.clip(q, float(st.get("lo", 0.0)), float(st.get("hi", 1.0)))
    return out


_LAYERS["res_qstart_r7"] = _res_qstart_r7


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R6 candidate layer (res_bankret)
# Bank-return inflow. During a drawdown the bank head G (the reservoir_sf bank store) sits well above the pool L and
# seepage returns to the reservoir; the inflow gauge reads it. Observed inflow += beta * max(0, G - L - th), G and L from
# the unchanged reservoir_sf path (start-of-step values). Level and outflow are unchanged. Fitted th=30, beta=0.01 on
# t <= 1150; late support: E103L continuation t > 1150 (drawdown to L ~ 600).
def _res_bankret(st, actions, initial, out):
    n = len(actions)
    L0 = _reservoir_level0(st, initial)
    inflow = _clock(st, n, L0)
    req = _control(st, actions, "release_rate") + _control(st, actions, "irrigation_allocation")
    c, k, tau_g, cap0, cap1, lcap = st["c"], st["k"], st["tauG"], st["cap0"], st["cap1"], st["Lcap"]
    beta, th = float(st["beta"]), float(st["th"])
    L, G = float(L0), float(L0) + st["goff"]
    ex = np.empty(n)
    for i in range(n):
        ex[i] = beta * max(0.0, G - L - th)
        deliv = max(0.0, min(req[i], cap0 + cap1 * (L - 800.0)))
        Ln = L + inflow[i] - deliv - c * L - k * (L - G)
        G += (L - G) / tau_g
        spill = max(0.0, Ln - lcap)
        L = min(max(Ln - spill, 0.0), lcap)
    out["inflow"] = np.asarray(out["inflow"], dtype=float) + ex
    return out


_LAYERS["res_bankret"] = _res_bankret


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R6 candidate layer (res_sf_capaer)
# Outlet capacity fouling keyed to aeration memory. Same volume balance as reservoir_sf, but the delivery capacity is
# cap0 + cap1 (L - 800) + a0 - g (1 - X), X = EMA_tau(aeration) starting at the reference aeration 1.0 on every reset.
# Capacity-limited rows after long high aeration run above the fitted line (P1 t 201-260: +0.35; E103L t 877-891: +0.1)
# and after long low aeration below it (E103L t 504-551: -0.2; continuation t 1151-1205 after 200 steps at aeration
# 0.38/0.09: -0.47, out of sample). Falls back to the unchanged reservoir_sf path on any failure.
def _res_capaer_path(st, actions, initial):
    n = len(actions)
    L0 = _reservoir_level0(st, initial)
    inflow = _clock(st, n, L0)
    req = _control(st, actions, "release_rate") + _control(st, actions, "irrigation_allocation")
    aer = np.array([min(max(_num(a.get("aeration"), 1.0), 0.0), 1.0) for a in actions], dtype=float)
    x = ema(aer, float(st["tau_a"]), 1.0)
    off = float(st["a0"]) - float(st["g_a"]) * (1.0 - x)
    c, k, tau_g, cap0, cap1, lcap = st["c"], st["k"], st["tauG"], st["cap0"], st["cap1"], st["Lcap"]
    L, G = float(L0), float(L0) + st["goff"]
    level, outflow, gap = np.empty(n), np.empty(n), np.empty(n)
    for i in range(n):
        gap[i] = G - L
        deliv = max(0.0, min(req[i], cap0 + cap1 * (L - 800.0) + off[i]))
        Ln = L + inflow[i] - deliv - c * L - k * (L - G)
        G += (L - G) / tau_g
        spill = max(0.0, Ln - lcap)
        L = min(max(Ln - spill, 0.0), lcap)
        level[i], outflow[i] = L, deliv + spill
    return level, outflow, inflow, gap


def _res_sf_capaer(st, actions, initial, out):
    try:
        level, outflow, inflow, _ = _res_capaer_path(st, actions, initial)
        if not (np.all(np.isfinite(level)) and np.all(np.isfinite(outflow))):
            raise ValueError("non-finite")
        out.update(level=level, inflow=inflow, outflow=outflow)
        return out
    except Exception:
        return _reservoir_sf(st, actions, initial, out)


_LAYERS["res_sf_capaer"] = _res_sf_capaer


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH W2 candidate layer (res_inlow)
# Low-level inflow plateau. Below ~700 the inflow gauge reads above the river clock (E103L continuation t > 1150, out of
# the R8 fit: +0.088 at model level < 600, +0.01-0.02 at 600-700, ~0 above 750). inflow += a * clip((Lhi - Lp) /
# (Lhi - Llo), 0, 1), Lp = previous-step model level (the reset reading at s = 0). Plateau below Llo, no extrapolation.
# Level and outflow unchanged.
def _res_inlow(st, actions, initial, out):
    n = len(actions)
    lv = np.asarray(out["level"], dtype=float)
    l0 = min(max(_num(initial.get("level"), float(st["L0_default"])), 0.0), float(st["Lcap"]) + 10.0)
    prev = np.concatenate([[l0], lv[:-1]])[:n]
    hi, lo = float(st["Lhi"]), float(st["Llo"])
    w = np.clip((hi - prev) / (hi - lo), 0.0, 1.0)
    out["inflow"] = np.asarray(out["inflow"], dtype=float) + float(st["a"]) * w
    return out


_LAYERS["res_inlow"] = _res_inlow
