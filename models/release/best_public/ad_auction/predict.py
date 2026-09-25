"""L1 forecaster + structure add-on layer (rung st1). Base: runtime/l1_predict.py, unchanged.
L1 forecaster: output-error state-space model in a contraction (modal) basis. Self-contained: numpy (+ scipy).

Rung L1 of the approved ladder. Per system, all observables jointly, standardized units (~):
    phi_t = [u_t, u_t^2, periodic terms where diagnosed]        u = controls normalized to their bounds
    z_t   = lam * z_{t-1} + (1 - |lam|) (B phi_t + b)            complex diagonal state, |lam_j| < 1
    z_0   = xbar + K s0                                          s0 = standardized initial reading, clipped to
                                                                 the range of training initials
    y~_t  = Re(C z_t) + D phi_t + d,   y = mu + sd * y~          clipped to the training envelope
A diagonal (normal) transition with |lam| < 1 is a contraction in the Euclidean norm, so rollouts stay bounded
for any schedule and any switching. The forecast is the median over the fitted members (seeds).
Any failure falls back to persistence.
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


def phi(model, actions):
    controls = model["controls"]
    n = len(actions)
    lo, hi = np.array(model["u_lo"]), np.array(model["u_hi"])
    U = np.empty((n, len(controls)))
    for j, c in enumerate(controls):
        U[:, j] = [float(a.get(c, model["r"][c])) if a.get(c) is not None else model["r"][c] for a in actions]
    U = np.clip((U - lo) / np.where(hi > lo, hi - lo, 1.0), -0.5, 1.5)
    cols = [U, U * U]
    if model.get("period"):
        t = np.arange(1, n + 1, dtype=float)
        P = model["period"]
        cols.append(np.column_stack([f(2 * math.pi * k * t / P) for k in (1, 2) for f in (np.sin, np.cos)]))
    return np.hstack(cols)


def s0_vec(model, initial):
    z = []
    for o, mu, sd in zip(model["obs_names"], model["y0_mu"], model["y0_sd"]):
        try:
            v = float(initial.get(o, mu))
        except (TypeError, ValueError):
            v = mu
        z.append((v - mu) / sd)
    z = np.clip(np.nan_to_num(np.array(z, dtype=float)), -4.0, 4.0)
    if "s0_lo" in model:                               # never extrapolate the initial-state map beyond training
        z = np.clip(z, np.array(model["s0_lo"]), np.array(model["s0_hi"]))
    return z


def filt(lam, x, z0):
    """z_t = lam * z_{t-1} + x_t for t = 1..T, with z_0 given; returns z_1..z_T."""
    if lfilter is not None:
        return lfilter([1.0], [1.0, -lam], x, zi=[lam * z0])[0]
    out, prev = np.empty(len(x), dtype=complex), z0
    for i, v in enumerate(x):
        prev = lam * prev + v
        out[i] = prev
    return out


def member(d):
    cx = lambda k: np.array(d[k + "_re"], dtype=float) + 1j * np.array(d[k + "_im"], dtype=float)  # noqa: E731
    return {"lam": cx("lam"), "B": cx("B"), "b": cx("b"), "xbar": cx("xbar"), "K": cx("K"), "C": cx("C"),
            "D": np.array(d["D"], dtype=float), "d": np.array(d["d"], dtype=float)}


def rollout(m, Phi, s0):
    V = (Phi @ m["B"].T + m["b"]) * (1.0 - np.abs(m["lam"]))       # unit DC gain per unit of B (conditioning)
    z0 = m["xbar"] + m["K"] @ s0
    Z = np.column_stack([filt(m["lam"][j], V[:, j], z0[j]) for j in range(len(m["lam"]))])
    return Z, (Z @ m["C"].T).real + Phi @ m["D"].T + m["d"]


def forecast(model, actions, initial=None):
    members = model.get("_members")
    if members is None:
        members = model["_members"] = [member(d) for d in model["members"]]
    Phi = phi(model, actions)
    s0 = s0_vec(model, initial or {})
    Yt = np.median(np.stack([rollout(m, Phi, s0)[1] for m in members]), axis=0)
    out = {}
    for i, o in enumerate(model["obs_names"]):
        ob = model["obs"][o]
        out[o] = np.clip(ob["mu"] + ob["sd"] * Yt[:, i], ob["lo"], ob["hi"])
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
