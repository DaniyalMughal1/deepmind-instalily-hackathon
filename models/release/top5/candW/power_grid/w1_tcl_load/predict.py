"""L1 forecaster + structure add-on layers (rungs st1/st2). Base: runtime/l1_predict.py, unchanged.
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
# A model may carry one layer or an ordered list of layers (each applied to the previous output). If a layer
# fails or returns a non-finite value, it is skipped and the previous outputs are kept.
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
    """Apply the model's structure layer, or its ordered list of layers; a layer that fails is skipped."""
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


# ---- traffic_empty_gate: apply-side code of src/layers/traffic_empty_gate.py, verbatim ----
def _make_traffic_empty_gate():
    import math

    import numpy as np

    KIND = "traffic_empty_gate"

    OBS = ("flow_a", "flow_b", "speed_a", "speed_b")

    BASE = "best_public_posthoc"

    N_DRAIN = 50.0          # drain-clock threshold in reference-share steps (Round 1 N; 8/8 r-drains end within 35)

    Q_LO = 0.05             # lower edge of the post-drain speed band = 5% quantile of post-drain training speeds (Round 1)

    T_REPORT = 20           # reset speed-reporting filter settles by step 20 (memo section 1.5)

    EPS = 1e-9

    ROUTES = (("flow_a", "speed_a", "a"), ("flow_b", "speed_b", "b"))

    CONTROLS = ("ramp_metering", "signal_timing")

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _control(st, actions, c):
        lo, hi = st["bounds"][c]
        ref = st["ref"][c]
        return np.array([min(max(_num(a.get(c) if isinstance(a, dict) else None, ref), lo), hi) for a in actions],
                        dtype=float)

    def empty_masks(st, actions):
        """Per route: (fresh, drained) boolean masks. fresh = no admission since reset (ramp == 0 at every step so far);
        drained = ramp == 0 and the route's green-share drain clock since the last admission step >= N."""
        n = len(actions)
        ramp = _control(st, actions, "ramp_metering")
        sig = _control(st, actions, "signal_timing")
        closed = ramp <= EPS
        fresh = np.cumprod(closed).astype(bool) if n else np.zeros(0, bool)
        share = {"a": sig, "b": 1.0 - sig}
        out = {}
        for _, _, k in ROUTES:
            credit = np.minimum(1.0, np.maximum(share[k], 0.0) / max(float(st[f"g_ref_{k}"]), 1e-6))
            drained = np.zeros(n, bool)
            clock = 0.0
            for t in range(n):
                clock = clock + credit[t] if closed[t] else 0.0
                drained[t] = closed[t] and clock >= st["N"]
            out[k] = (fresh, drained & ~fresh)
        return out

    def apply(st, actions, initial, out):
        """Copy of out with flow_a, flow_b, speed_a, speed_b replaced by the gated values. Never raises; finite outputs."""
        res = dict(out)
        try:
            n = len(actions)
            acts = [a if isinstance(a, dict) else {} for a in actions]
            em = empty_masks(st, acts)
            cap = float(st["cap"])
            late = np.arange(n) >= int(st.get("t_report", T_REPORT))
            new = {}
            for fo, so, k in ROUTES:
                fresh, drained = em[k]
                f = np.nan_to_num(np.asarray(out[fo], float), nan=0.0, posinf=0.0, neginf=0.0)
                s = np.nan_to_num(np.asarray(out[so], float), nan=cap, posinf=cap, neginf=0.0)
                f = np.where(fresh | drained, 0.0, np.maximum(f, 0.0))
                s = np.clip(s, 0.0, cap)
                vf = st["v_fresh"].get(k)
                if vf is not None:
                    s = np.where(fresh & late, min(max(float(vf), 0.0), cap), s)
                else:
                    drained = drained | fresh
                s = np.where(drained & late, np.clip(s, min(float(st["lo"][k]), cap), cap), s)
                new[fo], new[so] = f, s
            if all(len(v) == n and np.all(np.isfinite(v)) for v in new.values()):
                res.update(new)
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_empty_gate'] = _make_traffic_empty_gate()


# ---- power_grid_satclamp: apply-side code of src/layers/power_grid_satclamp.py, verbatim ----
def _make_power_grid_satclamp():
    import math

    import numpy as np

    KIND = "power_grid_satclamp"

    OBS = ("renewable_share",)

    BASE = "best_public_posthoc"

    SYSTEM = "power_grid"

    D_SAT = 105.0

    IC_BOX = 0.44

    D_MAX = 150.0

    TOL = 1e-6                     # 0.7 * 150 / 1 - 0.7 * 0.8 in floating point may land a hair off 105 / 0.44

    DISPATCH, IC, REN = "reserve_dispatch", "interconnector", "renewable_share"

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _control(st, actions, c):
        lo, hi = st["bounds"][c]
        ref = st["ref"][c]
        out = np.empty(len(actions), dtype=float)
        for i, a in enumerate(actions):
            v = a.get(c, ref) if isinstance(a, dict) else ref
            out[i] = min(max(_num(v, ref), lo), hi)
        return out

    def in_domain(st, d, ic):
        """Steps where the plateau is evidence-bounded (see module docstring). domain 'all' = dispatch >= d_sat only
        (kept for the sensitivity record; not the shipped setting)."""
        sat = d >= st["d_sat"] - TOL
        if st.get("domain", "box_chord") == "all":
            return sat
        ib, dm = st.get("ic_box", IC_BOX), st.get("d_max", D_MAX)
        chord = st["d_sat"] + np.maximum(ic - ib, 0.0) * (dm - st["d_sat"]) / (1.0 - ib)
        return sat & (d >= chord - TOL)

    def plateau(st, ic):
        icc = np.clip(ic, st["ic_lo"], st["ic_hi"])
        return np.clip(st["a"] + st["b"] * icc, 0.0, 1.0)

    def apply(st, actions, initial, out):
        """Copy of out with renewable_share replaced by the plateau on saturation-domain steps. Never raises."""
        new = dict(out)
        try:
            actions = list(actions) if actions is not None else []
            n = len(actions)
            base = np.asarray(out[REN], dtype=float).copy() if REN in out else np.full(n, st.get("y_default", 0.3))
            if len(base) != n:
                return new
            bad = ~np.isfinite(base)
            if bad.any():
                base[bad] = st.get("y_default", 0.3)
            if not st.get("active") or n == 0:
                new[REN] = base
                return new
            d = _control(st, actions, DISPATCH)
            ic = _control(st, actions, IC)
            sat = in_domain(st, d, ic)
            ren = np.where(sat, plateau(st, ic), base)
            if np.all(np.isfinite(ren)):
                new[REN] = ren
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS['power_grid_satclamp'] = _make_power_grid_satclamp()


# ---- market_trade_stock: apply-side code of src/layers/market_trade_stock.py, verbatim ----
def _make_market_trade_stock():
    import math

    import numpy as np

    KIND = "market_trade_stock"

    OBS = ("volume",)

    BASE = "best_public_posthoc"

    CONTROLS = ("interest_rate", "transaction_tax")

    TAX_P = 0.05                 # tax normaliser (reference pulse level = upper bound)

    WIN = 5                      # price-speed window (steps); pre-declared from the true-price mechanism check (3-5 best)

    T0 = 25                      # fit rows t >= 25 (reset transient gone: 0.69^25 ~ 1e-4)

    FLOOR_Q = 0.01               # floor = 1st percentile of training volume at t >= T0

    A_DEFAULT = 0.691            # identity pole used only if no training run gives a first-step ratio

    A_BOUNDS = (0.5, 0.9)

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _control(st, actions, c):
        lo, hi = st["bounds"][c]
        ref = st["ref"][c]
        out = np.empty(len(actions))
        for i, a in enumerate(actions):
            v = _num(a.get(c) if isinstance(a, dict) else None, ref)
            out[i] = min(max(v, lo), hi)
        return out

    def _speed(price, win, s_max=None):
        p = np.asarray(price, dtype=float)
        if len(p) == 0:
            return p
        p = np.where(np.isfinite(p), p, np.nan)
        if np.isnan(p).all():
            return np.zeros(len(p))
        # carry the last finite value forward (a non-finite base price never happens for st1, but never raise)
        first = p[np.isfinite(p)][0]
        for i in range(len(p)):
            if not math.isfinite(p[i]):
                p[i] = p[i - 1] if i > 0 else first
        pp = np.concatenate([np.full(win, p[0]), p])
        s = np.abs(pp[win:] - pp[:-win]) / float(win)
        return s if s_max is None else np.minimum(s, s_max)

    def _stock(q, a, v0):
        """v_t = a v_{t-1} + (1 - a) q_t, v_{-1} = v0."""
        out, v = np.empty(len(q)), float(v0)
        b = 1.0 - a
        for i, x in enumerate(q):
            v = a * v + b * x
            out[i] = v
        return out

    def apply(st, actions, initial, out):
        """Copy of `out` with only 'volume' replaced by the trade-flow stock. Never raises; finite, >= 0."""
        new = dict(out)
        try:
            n = len(actions)
            if n == 0:
                return new
            price = out.get("price") if isinstance(out, dict) else None
            if price is None or len(price) != n:
                s = np.zeros(n)
            else:
                s = _speed(price, st["win"], st["s_max"])
            tx = _control(st, actions, "transaction_tax") / st["tax_p"]
            q = st["floor"] + st["k"] * s + (st["c"] * s * tx if st.get("tax_term", True) else 0.0)
            q = np.maximum(q, 0.0)
            y0 = _num((initial or {}).get("volume"), st["y0_default"])
            y0 = min(max(y0, 0.0), st["y0_hi"])
            v = _stock(q, st["a"], y0)
            if len(v) == n and np.all(np.isfinite(v)):
                new["volume"] = np.maximum(v, 0.0)
        except Exception:
            pass
        return new
    return apply


_LAYERS['market_trade_stock'] = _make_market_trade_stock()


# ---- hospital_queue_mbenv: apply-side code of src/layers/hospital_queue_mbenv.py, verbatim ----
def _make_hospital_queue_mbenv():
    import math

    import numpy as np

    KIND = "hospital_queue_mbenv"

    OBS = ("queue", "discharges")

    BASE = "best_public_posthoc"

    CTRL = ("staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity")

    BOUNDS = {"staffing": (1.0, 20.0), "elective_scheduling": (0.0, 20.0), "diagnostic_allocation": (0.1, 0.8),
              "urgent_priority": (0.0, 1.0), "overtime": (0.0, 1.0), "followup_capacity": (0.0, 1.0)}

    REF = {"diagnostic_allocation": 0.4, "elective_scheduling": 0.0, "followup_capacity": 1.0, "overtime": 0.0,
           "staffing": 20.0, "urgent_priority": 0.6}

    WIN = 8                # smoothing window (steps) for capacity / reneging / plateau statistics (discharges are quantised)

    SAT_Q = 100.0          # a window is capacity-saturated when Q_{t-1} > SAT_Q throughout

    KAPPA_MARGIN = 1.10    # C_hi = 1.10 x the highest saturated productivity seen in training

    RHO_MARGIN = 1.25      # rho_hi = 1.25 x the highest elective-free per-capita loss seen in training

    PIN_MARGIN = 5.0       # pin_lo = lowest settled overflow plateau - 5

    FLOOR_WIT = 10         # floor / cap are used only when witnessed by >= 10 training steps at that extreme

    CONST = dict(WIN=WIN, SAT_Q=SAT_Q, KAPPA_MARGIN=KAPPA_MARGIN, RHO_MARGIN=RHO_MARGIN, PIN_MARGIN=PIN_MARGIN,
                 FLOOR_WIT=FLOOR_WIT)

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def controls(actions):
        """(n, 6) array of controls clipped to the public bounds; missing / non-numeric / NaN -> reference action r."""
        out = np.empty((len(actions), len(CTRL)))
        for i, a in enumerate(actions):
            a = a if isinstance(a, dict) else {}
            for j, c in enumerate(CTRL):
                lo, hi = BOUNDS[c]
                out[i, j] = min(max(_num(a.get(c), REF[c]), lo), hi)
        return out

    def m_of(dg, dg_lo):
        return np.minimum(np.maximum(dg, dg_lo), 1.0 - dg)

    def cap_hi(p, U):
        return p["kappa_hi"] * m_of(U[:, 2], p["dg_lo"]) * np.maximum(U[:, 0], p["s_lo"]) * (1.0 + U[:, 4])

    def lower_envelope(p, U):
        n = len(U)
        lo = np.full(n, -np.inf)
        if not p.get("envelope"):
            return lo
        fl = p["floor"] if p["floor"] is not None else 0.0
        C = cap_hi(p, U)
        q = fl
        for t in range(n):
            q = q + p["a0_lo"] - C[t] - p["rho_hi"] * max(q - fl, 0.0)
            q = min(max(q, fl), p["pin_lo"])
            lo[t] = q
        return lo

    def apply(st, actions, initial, out):
        """Copy of out with only OBS replaced. Never raises; outputs finite; on any failure returns the base output."""
        res = dict(out)
        try:
            n = len(actions)
            U = controls(actions)
            fl = st["floor"] if st["floor"] is not None else 0.0
            q = np.asarray(out["queue"], float).copy()
            q = np.where(np.isfinite(q), q, fl)
            q = np.maximum(q, np.maximum(lower_envelope(st, U), fl))
            if st["cap"] is not None:
                q = np.minimum(q, st["cap"])
            d = np.asarray(out["discharges"], float).copy()
            d = np.maximum(np.where(np.isfinite(d), d, 0.0), 0.0)
            if st.get("dcap"):
                d = np.minimum(d, cap_hi(st, U))
            if len(q) == n and len(d) == n and np.all(np.isfinite(q)) and np.all(np.isfinite(d)):
                res["queue"], res["discharges"] = q, d
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['hospital_queue_mbenv'] = _make_hospital_queue_mbenv()


# ---- supply_chain_order0: apply-side code of src/layers/supply_chain_order0.py, verbatim ----
def _make_supply_chain_order0():
    import math

    import numpy as np

    KIND = "supply_chain_order0"

    OBS = ("shipments", "inventory_supplier", "inventory_retail")

    BASE = "best_public_posthoc"

    CONTROLS = ("order_quantity", "lead_time_buy", "product_mix", "production_effort", "receiving_effort", "maintenance")

    N0, MULT, K_S, DEAD, RECV_MIN, PROD_MIN = 80, 1.5, 40, 3, 1.0, 1.0

    RESET_OFFSETS = 4                          # supplier reset law: per-step offsets for t = 0..3, then a constant slope

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _controls(st, actions):
        """(n, 6) array of controls clipped to bounds; missing / NaN -> reference action r."""
        out = np.empty((len(actions), len(CONTROLS)))
        for i, a in enumerate(actions):
            a = a if isinstance(a, dict) else {}
            for j, c in enumerate(CONTROLS):
                lo, hi = st["bounds"][c]
                out[i, j] = min(max(_num(a.get(c), st["ref"][c]), lo), hi)
        return out

    def states(st, actions, initial):
        """Per-step masks and targets. Returns dict of arrays (n,)."""
        u = _controls(st, actions)
        n = len(u)
        ref = np.array([st["ref"][c] for c in CONTROLS])
        cap = st["cap"]
        initial = initial if isinstance(initial, dict) else {}
        R0 = min(max(_num(initial.get("inventory_retail"), st["y0_default"]["inventory_retail"]), 0.0), 1e6)
        S0 = min(max(_num(initial.get("inventory_supplier"), st["y0_default"]["inventory_supplier"]), 0.0), cap)
        ship0 = np.zeros(n, bool)          # shipments = 0
        ret0 = np.zeros(n, bool)           # retail = 0
        retlaw = np.full(n, np.nan)        # retail from the reset drain law
        supval = np.full(n, np.nan)        # supplier override value
        empty, retail_zero, full = True, False, False
        reset_seg, reset_recv_ok, reset_prod_ok = True, True, True
        cur, last, credit, refill, onset_k, onset_from_empty, onset_from_full, onset_order = 0, 0, 0, 0, None, False, False, 0.0
        R_reset = R0
        for t in range(n):
            order, prod, recv = u[t, 0], u[t, 3], u[t, 4]
            if order > 0:
                if cur == 0:                                   # load onset
                    onset_k, onset_from_empty, onset_from_full, onset_order = 0, empty, full, order
                else:
                    onset_k = None if onset_k is None else onset_k + 1
                cur += 1
                last = cur
                reset_seg = False
                if onset_k is not None and onset_k < st["DEAD"]:
                    if onset_from_empty:
                        ship0[t] = True
                        if retail_zero:
                            ret0[t] = True
                    if onset_from_full and order == onset_order:
                        supval[t] = cap - onset_order
                empty, full, credit, refill = False, False, 0, 0
                if onset_k is not None and onset_k + 1 >= st["DEAD"]:
                    retail_zero = False
                continue
            # order == 0
            cur = 0
            onset_k = None
            if not empty:
                if recv >= st["RECV_MIN"]:
                    credit += 1
                if credit >= max(st["N0"], st["MULT"] * last):
                    empty, retail_zero = True, True
            if not full:
                if prod >= st["PROD_MIN"]:
                    refill += 1
                if refill >= st["K_S"]:
                    full = True
            if reset_seg:                                      # order 0 since reset: system empty from t = 0
                reset_recv_ok = reset_recv_ok and recv >= st["RECV_MIN"]
                reset_prod_ok = reset_prod_ok and abs(prod - ref[3]) < 1e-9
                if st["s_drain"] is not None and reset_recv_ok and not retail_zero:
                    R_reset = max(0.0, R_reset - st["s_drain"])
                    retlaw[t] = R_reset
                    if R_reset <= 0.0:
                        retail_zero = True
                if reset_prod_ok and not full and st["a"] is not None and st["g"] is not None:
                    a = st["a"]
                    v = S0 + (a[t] if t < len(a) else a[-1] + st["g"] * (t - len(a) + 1))
                    supval[t] = min(cap, max(0.0, v))
                    if v >= cap:
                        full = True
            if empty:
                ship0[t] = True
                if retail_zero:
                    ret0[t] = True
            if full:
                supval[t] = cap
        return {"ship0": ship0, "ret0": ret0, "retlaw": retlaw, "supval": supval}

    def apply(st, actions, initial, out):
        """Copy of out with only OBS replaced where the layer's state is verified. Never raises; outputs finite."""
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        try:
            n = len(actions)
            s = states(st, actions, initial)
            cap = st["cap"]
            ship = res["shipments"]
            sup = res["inventory_supplier"]
            ret = res["inventory_retail"]
            ship = np.where(np.isfinite(ship), ship, 0.0)
            sup = np.where(np.isfinite(sup), sup, cap)
            ret = np.where(np.isfinite(ret), ret, 0.0)
            sup = np.clip(sup, 0.0, cap)
            ship = np.where(s["ship0"], 0.0, ship)
            ret = np.where(s["ret0"], 0.0, np.where(np.isfinite(s["retlaw"]), s["retlaw"], ret))
            sup = np.where(np.isfinite(s["supval"]), s["supval"], sup)
            new = {"shipments": np.maximum(ship, 0.0), "inventory_supplier": np.clip(sup, 0.0, cap),
                   "inventory_retail": np.maximum(ret, 0.0)}
            if all(len(v) == n and np.all(np.isfinite(v)) for v in new.values()):
                res.update(new)
        except Exception:
            pass
        return res
    return apply


_LAYERS['supply_chain_order0'] = _make_supply_chain_order0()


# ---- wildlife_rtail: apply-side code of src/layers/wildlife_rtail.py, verbatim ----
def _make_wildlife_rtail():
    import math

    import numpy as np

    KIND = "wildlife_rtail"

    OBS = ("prey_north", "prey_south")

    BASE = "best_public_posthoc"

    CONTROLS = ("hunting_quota", "habitat_protection", "corridor_access")

    TOL = 0.03

    S_K = 100

    MIN_TAIL = 10

    H_DISABLED = 10 ** 9

    EPS = 1e-9

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _controls(st, actions):
        """Per-control arrays, clipped to the bounds; missing / NaN / non-numeric values default to the reference r."""
        cols = []
        for c in CONTROLS:
            lo, hi = st["bounds"][c]
            ref = st["ref"][c]
            vals = []
            for a in actions:
                v = a.get(c, ref) if isinstance(a, dict) else ref
                vals.append(min(max(_num(v, ref), lo), hi))
            cols.append(np.array(vals, dtype=float))
        return cols

    def r_run_length(st, actions):
        """s_t: consecutive steps at exactly r up to and including t."""
        at_r = np.ones(len(actions), bool)
        for c, u in zip(CONTROLS, _controls(st, actions)):
            at_r &= np.abs(u - st["ref"][c]) <= EPS
        s = np.zeros(len(actions), int)
        run = 0
        for i, flag in enumerate(at_r):
            run = run + 1 if flag else 0
            s[i] = run
        return s

    def apply(st, actions, initial, out):
        """Copy of out with prey replaced by K on r-hold tails (s_t >= H). Never raises; any failure or non-finite value
        returns the base output unchanged. Output is bounded (K is a training median of real prey)."""
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or int(st["H"]) >= H_DISABLED:
                return res
            K = [float(k) for k in st["K"]]
            if not all(math.isfinite(k) and k >= 0.0 for k in K):
                return res
            tail = r_run_length(st, actions) >= int(st["H"])
            if not tail.any():
                return res
            for i, o in enumerate(OBS):
                new = np.where(tail, K[i], np.asarray(out[o], float))
                if new.shape != (n,) or not np.all(np.isfinite(new)):
                    return dict(out)
                res[o] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['wildlife_rtail'] = _make_wildlife_rtail()


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH knob layer (pub_knob)
# Appended verbatim by public_top5/tools/mkvariant.py. Per-observable post-hoc ops applied after every other layer.
# Op types: affine (a*y + b), ctrl_scale (y * (1 - c * clip((x0 - x) / span, 0, 1))), floor, cap,
# cap_linear (min(y, a + k*x)), blend_alt ((1 - w) * y + w * alt), where alt comes from ./alt/ (forecast, never predict).
# Optional per op: gate {control, lo, hi, ref}, t_min (first step index), lo / hi (output clip),
# only_root_rows (apply only where no earlier layer changed the root output of this observable).
_PK_ALT = {}


def _pk_ctrl(actions, c, ref):
    out = np.empty(len(actions), dtype=float)
    for i, a in enumerate(actions):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        out[i] = v if math.isfinite(v) else float(ref)
    return out


def _pk_alt_forecast(dirname, actions, initial):
    import importlib.util
    d = Path(__file__).with_name(dirname)
    if dirname not in _PK_ALT:
        sp = importlib.util.spec_from_file_location("pk_alt_" + dirname, str(d / "predict.py"))
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        _PK_ALT[dirname] = (mod, json.loads((d / "model.json").read_text()))
    mod, am = _PK_ALT[dirname]
    with np.errstate(all="ignore"):
        return mod.forecast(am, actions, initial)


def _pub_knob(st, actions, initial, out):
    n = len(actions)
    t = np.arange(n)
    alt_cache = {}
    for op in st.get("ops", []):
        k = op["obs"]
        if k not in out:
            continue
        y = np.asarray(out[k], dtype=float)
        mask = t >= int(op.get("t_min", 0))
        if op.get("only_root_rows"):
            if "_root" not in alt_cache:
                alt_cache["_root"] = forecast(dict(_MODEL, structure=None), actions, initial)
            mask = mask & (y == np.asarray(alt_cache["_root"][k], dtype=float))
        g = op.get("gate")
        if g:
            xg = _pk_ctrl(actions, g["control"], g.get("ref", 0.0))
            mask = mask & (xg >= g.get("lo", -np.inf)) & (xg <= g.get("hi", np.inf))
        typ = op.get("type", "affine")
        if typ == "affine":
            z = op.get("a", 1.0) * y + op.get("b", 0.0)
        elif typ == "ctrl_scale":
            x = _pk_ctrl(actions, op["control"], op.get("ref", op["x0"]))
            f = np.clip((op["x0"] - x) / op["span"], 0.0, 1.0)
            z = y * (1.0 - op["c"] * f)
        elif typ == "floor":
            z = np.maximum(y, op["v"])
        elif typ == "cap":
            z = np.minimum(y, op["v"])
        elif typ == "cap_linear":
            x = _pk_ctrl(actions, op["control"], op.get("ref", 1.0))
            z = np.minimum(y, op["a"] + op["k"] * x)
        elif typ == "blend_alt":
            dn = op.get("alt_dir", "alt")
            if dn not in alt_cache:
                alt_cache[dn] = _pk_alt_forecast(dn, actions, initial)
            z = (1.0 - op["w"]) * y + op["w"] * np.asarray(alt_cache[dn][k], dtype=float)
        else:
            continue
        if "lo" in op:
            z = np.maximum(z, op["lo"])
        if "hi" in op:
            z = np.minimum(z, op["hi"])
        out[k] = np.where(mask, z, y)
    return out


_LAYERS["pub_knob"] = _pub_knob


# ------------------------------------------------------------------ R4 PUBLIC_TOP5 power_grid layer (pg_load_pd)
# Demand law for load. The load channel is re-forecast by a load-only modal output-error model whose inputs are
# price_signal and reserve_dispatch only (u and u^2, u normalised to the bounds, as in phi()). Interconnector and
# charging allowance do not enter demand: out of sample (W2, t 1326-1420) the true load stays at 92-94 while the
# interconnector steps .288 -> .1 -> 0 -> .2, and E102A / E102B show identical load with charging 0 vs 1.
# Fitted with the src/l1.py loss on every local row (public_top5/analysis/power_grid/r4_load_pd_deploy.py).
# Median over members, clipped to the load envelope. Frequency and renewable_share are unchanged.
def _pg_load_pd(st, actions, initial, out):
    n = len(actions)
    if n == 0 or "load" not in out:
        return out
    cols = []
    for c, lo, hi in zip(st["controls"], st["u_lo"], st["u_hi"]):
        ref = float(st["r"][c])
        v = np.empty(n, dtype=float)
        for i, a in enumerate(actions):
            x = a.get(c) if isinstance(a, dict) else None
            try:
                x = ref if x is None else float(x)
            except (TypeError, ValueError):
                x = ref
            v[i] = x if math.isfinite(x) else ref
        cols.append(np.clip((v - lo) / (hi - lo if hi > lo else 1.0), -0.5, 1.5))
    U = np.column_stack(cols)
    Phi = np.hstack([U, U * U])
    ys = []
    for m in st["members"]:
        lam = np.array(m["lam_re"], dtype=float) + 1j * np.array(m["lam_im"], dtype=float)
        B = np.array(m["B_re"], dtype=float) + 1j * np.array(m["B_im"], dtype=float)
        b = np.array(m["b_re"], dtype=float) + 1j * np.array(m["b_im"], dtype=float)
        xb = np.array(m["xbar_re"], dtype=float) + 1j * np.array(m["xbar_im"], dtype=float)
        C = np.array(m["C_re"], dtype=float) + 1j * np.array(m["C_im"], dtype=float)
        V = (Phi @ B.T + b) * (1.0 - np.abs(lam))
        Z = np.column_stack([filt(lam[j], V[:, j], xb[j]) for j in range(len(lam))])
        ys.append(((Z @ C.T).real + Phi @ np.array(m["D"], dtype=float).T + np.array(m["d"], dtype=float))[:, 0])
    y = st["mu"] + st["sd"] * np.median(np.stack(ys), axis=0)
    y = np.clip(y, st["lo"], st["hi"])
    if len(y) != n or not np.all(np.isfinite(y)):
        return out
    new = dict(out)
    new["load"] = y
    return new


_LAYERS["pg_load_pd"] = _pg_load_pd


# ------------------------------------------------------------------ R5 PUBLIC_TOP5 power_grid layer (pg_freq_ll)
# Frequency law driven by the load law. Frequency is a governor-damped response to the supply/demand imbalance; on
# local data it tracks the true load at about -0.02 Hz per load unit within a control regime. The frequency channel is
# re-forecast by a frequency-only modal output-error model whose inputs are the st2 phi columns (u, u^2 of all four
# controls) PLUS the upstream load forecast (out["load"], i.e. the pg_load_pd demand law, standardised). Fitted with
# the src/l1.py loss on every local row (public_top5/analysis/power_grid/r5_freq_ll_deploy.py). Out of sample
# (t <= 1150 fit) it matches st2 on W1 and beats it on W2. Median over members, clipped to the frequency envelope;
# optional weight w blends it with the incoming (st2) frequency: (1 - w) * st2 + w * law (w absent = 1).
def _pg_freq_ll(st, actions, initial, out):
    n = len(actions)
    if n == 0 or "load" not in out or "frequency" not in out:
        return out
    cols = []
    for c, lo, hi in zip(st["controls"], st["u_lo"], st["u_hi"]):
        ref = float(st["r"][c])
        v = np.empty(n, dtype=float)
        for i, a in enumerate(actions):
            x = a.get(c) if isinstance(a, dict) else None
            try:
                x = ref if x is None else float(x)
            except (TypeError, ValueError):
                x = ref
            v[i] = x if math.isfinite(x) else ref
        cols.append(np.clip((v - lo) / (hi - lo if hi > lo else 1.0), -0.5, 1.5))
    U = np.column_stack(cols)
    L = (np.asarray(out["load"], dtype=float) - float(st["l_mu"])) / float(st["l_sd"])
    if len(L) != n or not np.all(np.isfinite(L)):
        return out
    Phi = np.hstack([U, U * U, L[:, None]])
    ys = []
    for m in st["members"]:
        lam = np.array(m["lam_re"], dtype=float) + 1j * np.array(m["lam_im"], dtype=float)
        B = np.array(m["B_re"], dtype=float) + 1j * np.array(m["B_im"], dtype=float)
        b = np.array(m["b_re"], dtype=float) + 1j * np.array(m["b_im"], dtype=float)
        xb = np.array(m["xbar_re"], dtype=float) + 1j * np.array(m["xbar_im"], dtype=float)
        C = np.array(m["C_re"], dtype=float) + 1j * np.array(m["C_im"], dtype=float)
        V = (Phi @ B.T + b) * (1.0 - np.abs(lam))
        Z = np.column_stack([filt(lam[j], V[:, j], xb[j]) for j in range(len(lam))])
        ys.append(((Z @ C.T).real + Phi @ np.array(m["D"], dtype=float).T + np.array(m["d"], dtype=float))[:, 0])
    y = st["mu"] + st["sd"] * np.median(np.stack(ys), axis=0)
    y = np.clip(y, st["lo"], st["hi"])
    if len(y) != n or not np.all(np.isfinite(y)):
        return out
    w = float(st.get("w", 1.0))
    if w < 1.0:
        y = (1.0 - w) * np.asarray(out["frequency"], dtype=float) + w * y
    new = dict(out)
    new["frequency"] = y
    return new


_LAYERS["pg_freq_ll"] = _pg_freq_ll


# ------------------------------------------------------------------ R6 PUBLIC_TOP5 power_grid layer (pg_govlag_ren)
# Post-dispatch governor lag on the renewable share. While reserve dispatch over-supplies the grid (forecast frequency
# above f0) conventional output backs down; when the dispatch is withdrawn the conventional fleet lags (finite governor
# response), so for ~5-20 steps renewables carry a larger share of delivered generation. State: x_t = max(f_t - f0, 0)
# * min(d_t / 150, 1) with f = incoming frequency forecast, d = reserve_dispatch; g_t = max(x_t, a g_{t-1}),
# a = exp(-1 / tau); deficit D_t = g_t - x_t (zero at dispatch onset and in holds). renewable_share += k D_t, clipped.
# Fit (public_top5/analysis/power_grid/r6b_govlag_deploy.py) on E103L t <= 1150 + P1 + E101A/B; out of run E102A/B
# and late W2 (t 1326-1340) both improve. Frequency and load are unchanged.
def _pg_govlag_ren(st, actions, initial, out):
    n = len(actions)
    if n == 0 or "frequency" not in out or "renewable_share" not in out:
        return out
    f = np.asarray(out["frequency"], dtype=float)
    y = np.asarray(out["renewable_share"], dtype=float)
    if len(f) != n or len(y) != n or not np.all(np.isfinite(f)):
        return out
    d = np.empty(n, dtype=float)
    for i, a in enumerate(actions):
        v = a.get("reserve_dispatch") if isinstance(a, dict) else None
        try:
            v = 0.0 if v is None else float(v)
        except (TypeError, ValueError):
            v = 0.0
        d[i] = v if math.isfinite(v) else 0.0
    x = np.maximum(f - float(st["f0"]), 0.0) * np.clip(d / float(st["d_max"]), 0.0, 1.0)
    lam = math.exp(-1.0 / max(float(st["tau"]), 0.5))
    g = np.empty(n, dtype=float)
    s = 0.0
    for i in range(n):
        s = max(x[i], lam * s)
        g[i] = s
    z = np.clip(y + float(st["k"]) * (g - x), float(st["lo"]), float(st["hi"]))
    if not np.all(np.isfinite(z)):
        return out
    new = dict(out)
    new["renewable_share"] = z
    return new


_LAYERS["pg_govlag_ren"] = _pg_govlag_ren


# ------------------------------------------------------------------ W1 PUBLIC_TOP5 power_grid layer (pg_tcl_load)
# Thermostatic cooling-load population law for load (kit brief: price shifts thermostat bands; each load warms while
# off, cools while on and switches at separate upper and lower limits; a price pulse synchronises loads and causes a
# later rebound; every reset starts from the asynchronous population at reference price 0.8). A deterministic
# heterogeneous population (nt time constants x np phases, lognormal tau) runs on the price path only: temperature
# th += ((1 - m) - th) * (1 - exp(-1/tau)); band centre s0 + k * price, half width h; on -> off at th <= lower limit,
# off -> on at th >= upper limit. load_tcl = lag_beta(base - e * price + P * fraction_on). This reproduces the
# post-pulse floor (all loads off), the delayed synchronised rebound and the ~47-step damped oscillation that the linear
# demand law smooths out. Output: load = (1 - w g) * load_in + w g * load_tcl, g = 1 on the H steps after a price rise
# of >= dp to >= p_gate (while price stays >= p_gate; H = 0 means everywhere). Fit: public_top5/analysis/power_grid/
# w1_tcl_fit.py (validated leave-E103L-out). Frequency / renewable_share are unchanged by this layer.
def _pg_tcl_erfinv(x):
    a = 0.147
    ln = np.log(1.0 - x * x)
    t1 = 2.0 / (math.pi * a) + ln / 2.0
    return np.sign(x) * np.sqrt(np.sqrt(t1 * t1 - ln / a) - t1)


def _pg_tcl_load(st, actions, initial, out):
    n = len(actions)
    if n == 0 or "load" not in out:
        return out
    ref = float(st.get("p_ref", 1.5))
    pr = np.empty(n, dtype=float)
    for i, a in enumerate(actions):
        x = a.get("price_signal") if isinstance(a, dict) else None
        try:
            x = ref if x is None else float(x)
        except (TypeError, ValueError):
            x = ref
        pr[i] = min(max(x if math.isfinite(x) else ref, float(st.get("p_lo", 0.0))), float(st.get("p_hi", 2.0)))
    s0, k, h = float(st["s0"]), float(st["k"]), float(st["h"])
    nt, nph = int(st.get("nt", 16)), int(st.get("np", 24))
    z = (np.arange(nt) + 0.5) / nt
    tau = np.repeat(math.exp(float(st["lt0"])) * np.exp(float(st["sg"]) * math.sqrt(2.0) * _pg_tcl_erfinv(2.0 * z - 1.0)), nph)
    al = 1.0 - np.exp(-1.0 / tau)
    ph = np.tile((np.arange(nph) + 0.5) / nph, nt)
    c = s0 + k * float(st.get("p_init", 0.8))
    lo_, hi_ = min(max(c - h, 1e-3), 0.999), min(max(c + h, 2e-3), 0.9995)
    toff = tau * np.log((1.0 - lo_) / (1.0 - hi_))
    ton = tau * np.log(hi_ / lo_)
    tp = ph * (toff + ton)
    off = tp < toff
    th = np.where(off, 1.0 - (1.0 - lo_) * np.exp(-tp / tau), hi_ * np.exp(-(tp - toff) / tau))
    m = (~off).astype(float)
    frac = np.empty(n, dtype=float)
    for t in range(n):
        c = s0 + k * pr[t]
        th = th + ((1.0 - m) - th) * al
        m = np.where((m > 0.5) & (th <= c - h), 0.0, np.where((m < 0.5) & (th >= c + h), 1.0, m))
        frac[t] = m.mean()
    tgt = float(st["base"]) - float(st["e"]) * pr + float(st["P"]) * frac
    beta = 1.0 / (1.0 + math.exp(-float(st["lb"])))
    y = np.empty(n, dtype=float)
    v = tgt[0]
    for t in range(n):
        v = tgt[t] if t == 0 else v + (tgt[t] - v) * beta
        y[t] = v
    w = float(st.get("w", 1.0))
    x0 = np.asarray(out["load"], dtype=float)
    if len(x0) != n:
        return out
    H, pg, dp = int(st.get("H", 0)), float(st.get("p_gate", 1.2)), float(st.get("dp", 0.5))
    if H > 0:
        g = np.zeros(n, dtype=float)
        last = -10 ** 9
        for t in range(1, n):
            if pr[t] - pr[t - 1] >= dp and pr[t] >= pg:
                last = t
            if pr[t] < pg:
                last = -10 ** 9
            if t - last < H:
                g[t] = 1.0
        w = w * g
    y = np.clip((1.0 - w) * x0 + w * y, float(st.get("lo", 0.0)), float(st.get("hi", 1e9)))
    if not np.all(np.isfinite(y)):
        return out
    new = dict(out)
    new["load"] = y
    return new


_LAYERS["pg_tcl_load"] = _pg_tcl_load
