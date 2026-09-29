"""L1 forecaster + structure add-on layers (rungs st1-st3). Base: runtime/l1_predict.py, unchanged.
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


# ---- epidemic_seirs: apply-side code of src/layers/epidemic_seirs.py, verbatim ----
def _make_epidemic_seirs():
    import math

    import numpy as np

    KIND = "epidemic_seirs"

    OBS = ("daily_cases", "hospital_load")

    BASE = "best_public_chain"

    C_, H_ = "daily_cases", "hospital_load"

    CONTROLS = ("school_closure", "mask_mandate", "vaccination_rate")

    PNAMES = ["logb0", "logsig", "loggam", "logom", "logiota", "km", "kc", "logN", "S0", "logkap", "kv"]

    EXTRA = {"A": ["kA", "logtauA"], "B": ["logtauB"], "C": ["kC", "logrho"]}      # sensitivity only

    LO = {"logb0": -3, "logsig": -3, "loggam": -4, "logom": -9, "logiota": -14, "km": 0, "kc": -0.5, "logN": 5, "S0": 0.05,
          "logkap": -3, "kv": 0, "kA": 0, "logtauA": 0, "logtauB": 0, "kC": 0, "logrho": -5}

    HI = {"logb0": 1, "logsig": 0, "loggam": 0, "logom": -2, "logiota": -4, "km": 0.95, "kc": 0.9, "logN": 14, "S0": 1.0,
          "logkap": 2, "kv": 3, "kA": 0.9, "logtauA": 6, "logtauB": 5, "kC": 5, "logrho": 0}

    N_STARTS = 8                 # deterministic multi-start (seeded generator, lane anchor scheme); best cost wins

    START_SEED = 0

    NFEV_PER_PARAM = 250         # least_squares max_nfev = 250 * n_params (lane setting)

    LOG_FLOOR = 1.0              # log loss: log(max(c, 1)) - log(max(y, 1))

    CAP_THR = 150.0              # identity fitted on rows with H[t], H[t+1] <= 150 (cap regime excluded)

    D_GRID = tuple(range(0, 15))  # identity lag grid, chosen by training RSS

    D_T0 = 14                    # identity rows t >= 14 so every lag uses the same rows

    PLATEAU_BAND = 1.5           # cap = median of training beds within 1.5 of the training max (noiseless plateau)

    PLATEAU_MIN = 10

    DEFAULT_ID = {"a": 0.0493, "invT": 0.0665, "d": 5}   # memo all-run identity; only if a fold's fit is degenerate

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _controls(st, actions):
        """Per-control python lists, clipped to bounds; missing / NaN / non-numeric -> reference r."""
        cols = []
        for c in CONTROLS:
            lo, hi = st["bounds"][c]
            ref = st["ref"][c]
            col = []
            for a in actions:
                v = a.get(c, ref) if isinstance(a, dict) else ref
                x = _num(v, ref)
                col.append(lo if x < lo else (hi if x > hi else x))
            cols.append(col)
        return cols

    def seirs_cases(p, cl, mk, vr, c0, n):
        """Daily cases for n steps from the reset state set by the initial reading c0. p: dict of parameters."""
        b0 = math.exp(p["logb0"]); sg = math.exp(p["logsig"]); gm = math.exp(p["loggam"]); om = math.exp(p["logom"])
        io = math.exp(p["logiota"]); km = p["km"]; kc = p["kc"]; N = math.exp(p["logN"]); kap = math.exp(p["logkap"])
        kv = p["kv"]; S = p["S0"]
        kA = p.get("kA", 0.0); aA = 1.0 / math.exp(p["logtauA"]) if "logtauA" in p else 1.0
        aB = 1.0 / math.exp(p["logtauB"]) if "logtauB" in p else 1.0
        kC = p.get("kC", 0.0); rho = math.exp(p["logrho"]) if "logrho" in p else 0.0
        mechA, mechC = "kA" in p, "kC" in p
        E = c0 / (N * sg)
        I = kap * E
        if S + E + I > 1.0:                           # keep the reset state a distribution for any reading
            f = max(1.0 - S, 0.0) / (E + I) if E + I > 0 else 0.0
            E *= f
            I *= f
        R = max(0.0, 1.0 - S - E - I)
        V = 0.0; b = 0.0; G = 0.0; rel = 0.0
        out = [0.0] * n
        for t in range(n):
            c = cl[t]; m = mk[t]
            beta = b0 * (1.0 - km * m) * (1.0 - kc * c)
            if mechA:
                b += aA * (0.5 * (c + m) - b)
                beta *= (1.0 - kA * b)
            if mechC:
                rel = rho * (1.0 - c) * G
                G += c - rel
                beta *= (1.0 + kC * rel)
            inf = beta * S * (I + io)
            if inf > S:
                inf = S
            elif inf < 0.0:
                inf = 0.0
            vac = kv * vr[t] * S
            if vac > S - inf:
                vac = S - inf
            onset = sg * E
            rec = gm * I
            wan = om * R
            vim = aB * V
            out[t] = N * onset
            S += -inf - vac + wan
            E += inf - onset
            I += onset - rec
            R += rec - wan + vim
            V += vac - vim
        return out

    def hosp_path(C, h0, c0, a, invT, d, cap, q):
        """Beds from cases through the identity with cap and waiting list. C[-1] = c0, C[< -1] = q c0 (pre-history)."""
        n = len(C)
        rho = 1.0 - invT
        H = h0
        W = 0.0
        out = [0.0] * n
        pre = q * c0
        for t in range(n):
            j = t - 1 - d
            cj = C[j] if j >= 0 else (c0 if j == -1 else pre)
            hn = rho * H + a * cj + W
            if hn > cap:
                W = hn - cap
                hn = cap
            else:
                W = 0.0
            H = hn
            out[t] = hn
        return out

    def apply(st, actions, initial, out):
        """Copy of out with daily_cases and hospital_load replaced by the SEIRS + identity forecast. Never raises; on any
        failure or non-finite value returns out unchanged (incumbent fallback)."""
        new = dict(out)
        try:
            if not st.get("ok") or not st.get("p"):
                return new
            n = len(actions)
            if n == 0:
                return new
            initial = initial if isinstance(initial, dict) else {}
            c0 = _num(initial.get(C_), st["c0_ref"])
            c0 = min(max(c0, 0.0), st["c0_hi"])
            h0 = _num(initial.get(H_), st["h0_ref"])
            h0 = min(max(h0, 0.0), st["cap"])
            cl, mk, vr = _controls(st, actions)
            C = seirs_cases(st["p"], cl, mk, vr, c0, n)
            C = np.clip(np.asarray(C, float), st["c_lo"], st["c_hi"])
            H = np.asarray(hosp_path(C.tolist(), h0, c0, float(st["a"]), float(st["invT"]), int(st["d"]),
                                     float(st["cap"]), float(st["q"])), float)
            H = np.clip(H, 0.0, float(st["cap"]))
            if C.shape == (n,) and H.shape == (n,) and np.all(np.isfinite(C)) and np.all(np.isfinite(H)):
                new[C_], new[H_] = C, H
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS['epidemic_seirs'] = _make_epidemic_seirs()


# ---- social_contagion_compartments: apply-side code of src/layers/social_contagion_compartments.py, verbatim ----
def _make_social_contagion_compartments():
    import math

    import numpy as np

    KIND = "social_contagion_compartments"

    OBS = ("adopters_a", "adopters_b")

    BASE = "best_public_chain"

    CONTROLS = ("seeding", "incentive", "bridge_outreach")

    K_STAGES = 3

    PROMISE_NORM = 2.0          # incentive upper bound (brief)

    Y0_CLAMP = (0.5, 1.5)

    NAMES = ("Na", "Nb", "sa", "sb", "wa", "wb", "xab", "xba", "tb", "tauT", "W", "k0", "k1", "da", "db", "tauR", "dH",
             "tauE", "kE")

    INIT = dict(Na=260.0, Nb=180.0, sa=1.0, sb=0.3, wa=0.03, wb=0.03, xab=0.005, xba=0.005, tb=0.02, tauT=60.0, W=8.0,
                k0=0.6, k1=0.2, da=0.025, db=0.025, tauR=60.0, dH=0.1, tauE=15.0, kE=0.2)

    LO = dict(Na=120.0, Nb=80.0, sa=1e-3, sb=1e-4, wa=1e-4, wb=1e-4, xab=1e-6, xba=1e-6, tb=1e-6, tauT=5.0, W=3.0,
              k0=0.05, k1=1e-4, da=1e-3, db=1e-3, tauR=2.0, dH=1e-3, tauE=1.0, kE=1e-4)

    HI = dict(Na=2000.0, Nb=2000.0, sa=20.0, sb=10.0, wa=0.5, wb=0.5, xab=0.2, xba=0.2, tb=5.0, tauT=1000.0, W=30.0,
              k0=1.0, k1=0.5, da=0.3, db=0.3, tauR=1000.0, dH=1.0, tauE=1000.0, kE=2.0)

    STARTS = ({},
              {"W": 6.0, "tauE": 40.0, "kE": 0.5, "da": 0.015, "dH": 0.2},
              {"Na": 400.0, "Nb": 300.0, "tauE": 8.0, "tauR": 150.0, "k0": 0.4, "k1": 0.3},
              {"sa": 3.0, "wa": 0.08, "da": 0.04, "tauT": 150.0, "tauE": 25.0, "kE": 0.1},
              {"Na": 800.0, "Nb": 600.0, "W": 10.0, "dH": 0.05, "tauR": 20.0, "kE": 0.3, "tauE": 30.0},
              {"sa": 1.5, "sb": 0.8, "wa": 0.02, "wb": 0.02, "da": 0.01, "db": 0.01, "tauR": 60.0, "dH": 0.1})

    MAX_NFEV = 600

    BOUNDS = {"seeding": (0.0, 10.0), "incentive": (0.0, 2.0), "bridge_outreach": (0.0, 1.0)}

    REF = {"seeding": 0.0, "incentive": 0.0, "bridge_outreach": 0.0}

    def simulate(th, U, y0, K=K_STAGES, pnorm=PROMISE_NORM, breach="abs"):
        """th: dict of the 19 parameters; U: (n, 3) clipped controls; y0: (2,) initial readings. Returns (n, 2)."""
        Na, Nb, sa, sb = th["Na"], th["Nb"], th["sa"], th["sb"]
        wa, wb, xab, xba, tb, tauT = th["wa"], th["wb"], th["xab"], th["xba"], th["tb"], th["tauT"]
        rate = min(1.0, K / th["W"])
        k0, k1, da, db, tauR = th["k0"], th["k1"], th["da"], th["db"], th["tauR"]
        dH, aE, kE = th["dH"], 1.0 / th["tauE"], th["kE"]
        Ma, Mb = float(y0[0]), float(y0[1])
        Ha = Hb = Pa = Pb = 0.0
        Qa = [0.0] * K
        Qb = [0.0] * K
        Ra = Rb = T = E = 0.0
        n = len(U)
        out = np.empty((n, 2))
        half = 1.0 / pnorm
        rel = breach == "rel"
        for t in range(n):
            s, inc, br = U[t, 0], U[t, 1], U[t, 2]
            L = s * (1.0 - br)
            B = s * br
            fa = 1.0 - (Ma + sum(Qa) + Ra) / Na
            fb = 1.0 - (Mb + sum(Qb) + Rb) / Nb
            fa = fa if fa > 0.0 else 0.0
            fb = fb if fb > 0.0 else 0.0
            Ja = fa * (sa * L + wa * Ma + xba * Mb)
            Jb = fb * (sb * L + wb * Mb + xab * Ma + tb * T)
            T += B - T / tauT
            ra = Qa[K - 1] * rate
            rb = Qb[K - 1] * rate
            for k in range(K - 1, 0, -1):
                Qa[k] += (Qa[k - 1] - Qa[k]) * rate
                Qb[k] += (Qb[k - 1] - Qb[k]) * rate
            Qa[0] += Ja - Qa[0] * rate
            Qb[0] += Jb - Qb[0] * rate
            conv = k0 + k1 * inc - kE * E
            conv = 1.0 if conv > 1.0 else (0.0 if conv < 0.0 else conv)
            oa = ra * conv
            ob = rb * conv
            pa = Pa / Ha if Ha > 1e-9 else 0.0
            pb = Pb / Hb if Hb > 1e-9 else 0.0
            if rel:
                ga = 1.0 - inc / pa if pa > 1e-9 else 0.0
                gb = 1.0 - inc / pb if pb > 1e-9 else 0.0
                ha = dH * Ha * ga if ga > 0.0 else 0.0
                hb = dH * Hb * gb if gb > 0.0 else 0.0
            else:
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

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def controls(actions):
        """(n, 3) array of controls clipped to the brief bounds; missing / NaN / non-numeric -> reference r (0)."""
        try:
            n = len(actions)
        except TypeError:
            return np.zeros((0, 3))
        U = np.zeros((n, 3))
        for i, a in enumerate(actions):
            for j, c in enumerate(CONTROLS):
                v = a.get(c, REF[c]) if isinstance(a, dict) else REF[c]
                lo, hi = BOUNDS[c]
                x = _num(v, REF[c])
                U[i, j] = lo if x < lo else (hi if x > hi else x)
        return U

    def _reading(initial, o, st):
        try:
            y0 = float((initial or {}).get(o, st["y0_bar"][o]))
        except (TypeError, ValueError, AttributeError):
            y0 = st["y0_bar"][o]
        if not math.isfinite(y0):
            y0 = st["y0_bar"][o]
        return min(max(y0, st["y0_lo"][o]), st["y0_hi"][o])

    def apply(st, actions, initial, out):
        """Copy of out with OBS replaced by the compartment model. Never raises; any failure or non-finite value returns
        the incumbent (base) output for that call unchanged."""
        res = dict(out) if isinstance(out, dict) else {}
        try:
            U = controls(actions)
            n = len(U)
            if n == 0:
                return res
            th = st["theta"]
            for k in NAMES:
                v = th.get(k)
                if not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0.0:
                    return res
            y0 = np.array([_reading(initial, o, st) for o in OBS])
            P = simulate(th, U, y0, K=int(st.get("K", K_STAGES)), pnorm=float(st.get("pnorm", PROMISE_NORM)),
                         breach=st.get("breach", "abs"))
            if P.shape != (n, 2) or not np.all(np.isfinite(P)):
                return res
            for j, o in enumerate(OBS):
                res[o] = np.clip(P[:, j], 0.0, float(st["hi"][o]))
        except Exception:
            return dict(out) if isinstance(out, dict) else {}
        return res
    return apply


_LAYERS['social_contagion_compartments'] = _make_social_contagion_compartments()


# ---- ad_auction_reach: apply-side code of src/layers/ad_auction_reach.py, verbatim ----
def _make_ad_auction_reach():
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
    return apply


_LAYERS['ad_auction_reach'] = _make_ad_auction_reach()


# ---- ad_pacing_throttle (PUBLIC_TOP5 R3 candidate): budget pacing throttles the reported win fraction ----
# When the reach-law spend w * p(bid) * Opp exceeds budget_cap, the platform paces participation, so the observed win
# fraction falls toward the effective win s / (p Opp) = w * f with f = min(1, cap / (w p Opp)). The layer re-runs the
# frozen reach law (same parameters and depletion as ad_auction_reach, driven by the same chain win) to get f, and
# returns win_rate * f ** gamma. Spend and conversions are untouched. Any failure returns the incumbent output.
def _make_ad_pacing_throttle():
    import math

    import numpy as np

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

    def throttle(par, win, bid, cap, br, edges):
        c, g, beta, kappa, tau = (float(v) for v in par)
        edges = np.asarray(edges, dtype=float)
        lo, width = edges[:-1], edges[1:] - edges[:-1]
        e = edges ** g
        m = c * (e[1:] - e[:-1])
        A = np.ones(len(m))
        rec = 1.0 / tau
        n = len(win)
        f = np.ones(n)
        for t in range(n):
            cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
            opp = float(np.dot(m * cov, A))
            pr = 1.0 - math.exp(-bid[t] / beta) if bid[t] > 0.0 else 0.0
            w = win[t]
            w = 0.0 if not (w > 0.0) else min(w, 1.0)
            po = pr * opp
            s = min(max(cap[t], 0.0), w * po)
            if w * po > 1e-12:
                f[t] = min(1.0, s / (w * po))
            weff = s / po if po > 1e-12 else 0.0
            A = np.clip(A * (1.0 - min(kappa * weff, 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
        return f

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "win_rate" not in out:
                return res
            win0 = np.asarray(out["win_rate"], dtype=float)
            if len(win0) != n:
                return res
            win = np.where(np.isfinite(win0), win0, 0.0)
            bid = _control(st, actions, "bid")
            cap = _control(st, actions, "budget_cap")
            br = _control(st, actions, "targeting_breadth")
            par = [float(st["par"][k]) for k in ("c", "g", "beta", "kappa", "tau")]
            gam = float(st["gamma"])
            if not all(math.isfinite(v) for v in par + [gam]) or par[4] <= 0 or par[0] <= 0 or gam < 0:
                return res
            f = throttle(par, win, bid, cap, br, st["edges"])
            new = win0 * np.clip(f, 0.0, 1.0) ** gam
            if len(new) == n and np.all(np.isfinite(new)):
                res["win_rate"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_pacing_throttle'] = _make_ad_pacing_throttle()


# ---- ad_conv_funnel (PUBLIC_TOP5 R4 candidate): conversions from a per-audience purchase funnel ----
# Replaces conversions only. Driven by the final spend output and the actions: the frozen reach law (same parameters as
# ad_auction_reach) is replayed on that spend to recover each audience bin's availability A and share of impressions.
# Per bin: impressions = spend / price(bid) x share; purchase starts = impressions x eff(bin) x (u + (1-u) P) x C, where
# P is a preparation stock raised by exposure (broad introduction primes later follow-up) and C is the convertible pool
# (converted customers take time to become available again). Started purchases complete after a fulfillment delay
# (kernel, dead time 2 steps) and then compete for a saturating fulfillment capacity F in work units, with work per
# purchase rising with audience breadth. Any failure returns the incumbent output unchanged.
def _make_ad_conv_funnel():
    import math

    import numpy as np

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

    def _kernel(knots, vals, dmax):
        d = np.arange(dmax)
        h = np.interp(d, np.asarray(knots, dtype=float), np.abs(np.asarray(vals, dtype=float)), left=0.0, right=0.0)
        h[d < 2] = 0.0
        s = float(h.sum())
        if not (s > 0.0) or not math.isfinite(s):
            return None
        return h / s

    def funnel(st, spend, bid, cap, br):
        c, g, beta, kappa, tau = (float(st["reach"][k]) for k in ("c", "g", "beta", "kappa", "tau"))
        cp = st["conv"]
        e0, a, u, alpha, delta = (float(cp[k]) for k in ("e0", "a", "u", "alpha", "delta"))
        F, b, hs, bp, kc, tc = (float(cp[k]) for k in ("F", "b", "hs", "bp", "kc", "tc"))
        dmax = int(st["dmax"])
        h = _kernel(st["knots"], cp["h"], dmax)
        if h is None or tau <= 0 or tc <= 0 or bp <= 0 or beta <= 0 or F <= 0:
            return None
        edges = np.asarray(st["edges"], dtype=float)
        lo, width = edges[:-1], edges[1:] - edges[:-1]
        mid = 0.5 * (edges[:-1] + edges[1:])
        ee = edges ** g
        m = c * (ee[1:] - ee[:-1])
        eff = e0 * np.exp(-a * mid)
        w = np.exp(b * mid)
        nb = len(m)
        n = len(spend)
        A = np.ones(nb)
        P = np.zeros(nb)
        C = np.ones(nb)
        rec, rc = 1.0 / tau, 1.0 / tc
        starts = np.zeros((n, nb))
        for t in range(n):
            cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
            mc = m * cov * A
            opp = float(mc.sum())
            bt = bid[t]
            pr = 1.0 - math.exp(-bt / beta) if bt > 0.0 else 0.0
            s = min(max(spend[t], 0.0), max(cap[t], 0.0)) if bt > 0.0 else 0.0
            po = pr * opp
            weff = s / po if po > 1e-12 else 0.0
            if opp > 1e-12 and bt > 0.0:
                price = 1.0 - math.exp(-bt / bp)
                imp = s / price if price > 1e-12 else 0.0
                stt = (imp / opp) * mc * eff * (u + (1.0 - u) * P) * C
            else:
                stt = np.zeros(nb)
            starts[t] = stt
            P = np.clip(P + alpha * (weff * cov * A) * (1.0 - P) - delta * P, 0.0, 1.0)
            C = np.clip(C - kc * stt / m + (1.0 - C) * rc, 0.0, 1.0)
            A = np.clip(A * (1.0 - min(kappa * min(weff, 1.0), 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
        ready = np.zeros_like(starts)
        for d in range(2, min(dmax, n)):
            if h[d] > 0.0:
                ready[d:] += h[d] * starts[:n - d]
        out = np.zeros(n)
        back = np.zeros(nb)
        for t in range(n):
            q = back + ready[t]
            work = float(q @ w)
            if work <= 1e-12:
                back = q
                continue
            served = min(work, F * work / (work + hs))
            phi = served / work
            out[t] = phi * float(q.sum())
            back = (1.0 - phi) * q
        return out

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "spend" not in out or "conversions" not in out:
                return res
            spend = np.asarray(out["spend"], dtype=float)
            if len(spend) != n or not np.all(np.isfinite(spend)):
                return res
            bid = _control(st, actions, "bid")
            cap = _control(st, actions, "budget_cap")
            br = _control(st, actions, "targeting_breadth")
            new = funnel(st, spend, bid, cap, br)
            if new is None or len(new) != n or not np.all(np.isfinite(new)):
                return res
            new = np.clip(new, 0.0, float(st.get("hi", 1e9)))
            blend = float(st.get("blend", 1.0))
            if not (0.0 <= blend <= 1.0):
                return res
            base = np.asarray(out["conversions"], dtype=float)
            res["conversions"] = blend * new + (1.0 - blend) * base
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_conv_funnel'] = _make_ad_conv_funnel()


# ---- ad_win_rival (PUBLIC_TOP5 R4 candidate): auction win from per-audience rival pressure ----
# Replaces win_rate only (spend and conversions untouched); placed after ad_auction_reach and before ad_pacing_throttle,
# so the frozen throttle paces this win. Rival capital leaves the audience bins we target and returns when we leave:
# per bin R_i relaxes toward 1 - lam cov_i (tau when falling, tau_up when rising) from R_i = 1 at reset. Bin win
# w_i = wmax (1 - exp(-(bid / (s R_i))^k)); win = sum_i share_i w_i x exp(-gam (breadth - 0.55)), where share_i is the
# bin's share of reachable opportunities from the frozen reach law replayed on the spend output. Any failure returns the
# incumbent output unchanged.
def _make_ad_win_rival():
    import math

    import numpy as np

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

    def rival(st, spend, bid, cap, br):
        c, g, beta, kappa, tau = (float(st["reach"][k]) for k in ("c", "g", "beta", "kappa", "tau"))
        wp = st["win"]
        wmax, s, k, gam, lam, tr, tu = (float(wp[q]) for q in ("wmax", "s", "k", "gam", "lam", "tau", "tau_up"))
        if tau <= 0 or tr <= 0 or tu <= 0 or s <= 0 or beta <= 0:
            return None
        edges = np.asarray(st["edges"], dtype=float)
        lo, width = edges[:-1], edges[1:] - edges[:-1]
        ee = edges ** g
        m = c * (ee[1:] - ee[:-1])
        nb = len(m)
        n = len(spend)
        A = np.ones(nb)
        R = np.ones(nb)
        rec = 1.0 / tau
        out = np.zeros(n)
        for t in range(n):
            cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
            mc = m * cov * A
            opp = float(mc.sum())
            bt = bid[t]
            pr = 1.0 - math.exp(-bt / beta) if bt > 0.0 else 0.0
            sp = min(max(spend[t], 0.0), max(cap[t], 0.0)) if bt > 0.0 else 0.0
            po = pr * opp
            weff = min(sp / po, 1.0) if po > 1e-12 else 0.0
            if bt > 0.0 and opp > 1e-12:
                wb = wmax * (1.0 - np.exp(-(bt / (s * np.maximum(R, 1e-3))) ** k))
                out[t] = float(np.dot(mc / opp, wb)) * math.exp(-gam * (br[t] - 0.55))
            req = 1.0 - lam * cov if bt > 0.0 else np.ones(nb)
            R = R + (req - R) * np.where(req < R, 1.0 / tr, 1.0 / tu)
            A = np.clip(A * (1.0 - min(kappa * weff, 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
        return out

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "spend" not in out or "win_rate" not in out:
                return res
            spend = np.asarray(out["spend"], dtype=float)
            if len(spend) != n or not np.all(np.isfinite(spend)):
                return res
            bid = _control(st, actions, "bid")
            cap = _control(st, actions, "budget_cap")
            br = _control(st, actions, "targeting_breadth")
            new = rival(st, spend, bid, cap, br)
            if new is None or len(new) != n or not np.all(np.isfinite(new)):
                return res
            new = np.clip(new, 0.0, 1.0)
            blend = float(st.get("blend", 1.0))
            if not (0.0 <= blend <= 1.0):
                return res
            base = np.asarray(out["win_rate"], dtype=float)
            res["win_rate"] = blend * new + (1.0 - blend) * base
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_win_rival'] = _make_ad_win_rival()


# ---- ad_spend_r6 (PUBLIC_TOP5 R6 candidate): regime-specific spend laws for the reference and pulse actions ----
# The reach-depletion spend law under-reads the reference hold (steady state after any history) and the pulse holds. Each
# stash layer sits right after ad_auction_reach (win_rate there is still the un-throttled rival win) and runs the same
# reach-depletion law (the ad_auction_reach code) over the whole episode with its own parameters, keeping the path under a
# private key (st["key"]). The swap layer sits last and, on rows whose action lies inside a rule's gate box, moves the
# stashed path into spend. win_rate and conversions are untouched (the funnel keeps the incumbent spend). predict() reads
# only the observable names, so the private keys are inert; on any failure each layer returns the incumbent output.
def _make_ad_spend_r6():
    import math

    import numpy as np

    PREFIX = "_ad_spend_r6"

    def _val(a, c, ref):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        return v if math.isfinite(v) else float(ref)

    def stash(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            key = PREFIX + str(st.get("key", ""))
            new = _LAYERS["ad_auction_reach"](st, actions, initial, dict(out))
            s = np.asarray(new.get("spend"), dtype=float)
            if n and len(s) == n and np.all(np.isfinite(s)):
                res[key] = s
        except Exception:
            res = dict(out)
        return res

    def swap(st, actions, initial, out):
        res = {k: v for k, v in out.items() if not str(k).startswith(PREFIX)}
        try:
            n = len(actions)
            if "spend" not in res or n == 0:
                return res
            spend = np.asarray(res["spend"], dtype=float).copy()
            tol = float(st.get("tol", 1e-6))
            for rule in st.get("rules", []):
                s = out.get(PREFIX + str(rule.get("key", "")))
                if s is None:
                    continue
                s = np.asarray(s, dtype=float)
                if len(s) != n or not np.all(np.isfinite(s)):
                    continue
                m = np.ones(n, dtype=bool)
                for c, (lo, hi) in rule["gate"].items():
                    ref = st.get("ref", {}).get(c, lo)
                    x = np.array([_val(a, c, ref) for a in actions], dtype=float)
                    m &= (x >= float(lo) - tol) & (x <= float(hi) + tol)
                spend = np.where(m, s, spend)
            if len(spend) == n and np.all(np.isfinite(spend)):
                res["spend"] = spend
        except Exception:
            return {k: v for k, v in out.items() if not str(k).startswith(PREFIX)}
        return res
    return stash, swap


_LAYERS['ad_spend_r6_stash'], _LAYERS['ad_spend_r6_swap'] = _make_ad_spend_r6()


# ---- ad_win_r8_return (PUBLIC_TOP5 R8 candidate): rival capital returns slowly after a high-win hold ----
# On return to the reference action after an unpaced hold with a high win fraction (pulse-like holds), the observed win
# sits above the reference level and decays back over ~10 steps: rivals that retreated while we out-bid them come back
# gradually. State X follows the excess win max(0, win - w0) of unpaced non-reference rows (spend below cap) with time
# constant tau_in; paced or zero-bid rows pull X toward 0. On reference rows X decays with tau_out and win += a * X.
# Appended last, so only win_rate on reference rows changes; spend and conversions are untouched. Any failure returns
# the incumbent output unchanged.
def _make_ad_win_r8_return():
    import math

    import numpy as np

    def _val(a, c, ref):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        return v if math.isfinite(v) else float(ref)

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "win_rate" not in out or "spend" not in out:
                return res
            win = np.asarray(out["win_rate"], dtype=float)
            sp = np.asarray(out["spend"], dtype=float)
            if len(win) != n or len(sp) != n or not (np.all(np.isfinite(win)) and np.all(np.isfinite(sp))):
                return res
            ref = st["ref"]
            tol = float(st.get("tol", 1e-6))
            w0, a = float(st["w0"]), float(st["a"])
            ti, to = float(st["tau_in"]), float(st["tau_out"])
            pace = float(st.get("pace", 0.98))
            if not (ti >= 1.0 and to >= 1.0 and math.isfinite(w0 + a)):
                return res
            new = win.copy()
            X = 0.0
            for t in range(n):
                act = actions[t]
                vals = {c: _val(act, c, ref[c]) for c in ref}
                isref = all(abs(vals[c] - float(ref[c])) <= tol for c in ref)
                if isref:
                    X *= 1.0 - 1.0 / to
                    new[t] = win[t] + a * X
                else:
                    unpaced = vals["bid"] > 0.0 and sp[t] < pace * vals["budget_cap"]
                    drive = max(0.0, win[t] - w0) if unpaced else 0.0
                    X += (drive - X) / ti
            new = np.clip(new, 0.0, 1.0)
            if len(new) == n and np.all(np.isfinite(new)):
                res["win_rate"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_win_r8_return'] = _make_ad_win_r8_return()


# ---- ad_ref_plateau (PUBLIC_TOP5 W1 candidate): slow approach of reference-hold spend to its long-run plateau ----
# Rows with bid and targeting_breadth at the reference values (any budget_cap; a non-binding cap does not change the
# auction) count a hold age that restarts whenever bid or breadth leaves the reference. Spend on those rows gains
# D * (1 - exp(-age / tau)) and is re-clipped to [0, budget_cap]: local reference holds approach a plateau near 12.75
# from both sides (after pulses 12.6 and rising at age 110, after reset 13.2 and falling at age 90), while the
# reference-law spend settles at 12.27. win_rate and conversions are untouched. Any failure returns the incumbent output.
def _make_ad_ref_plateau():
    import math

    import numpy as np

    def _val(a, c, ref):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        return v if math.isfinite(v) else float(ref)

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "spend" not in out:
                return res
            sp = np.asarray(out["spend"], dtype=float)
            if len(sp) != n or not np.all(np.isfinite(sp)):
                return res
            ref = st["ref"]
            tol = float(st.get("tol", 1e-6))
            D, tau = float(st["D"]), float(st["tau"])
            if not (math.isfinite(D) and math.isfinite(tau) and tau >= 1.0):
                return res
            new = sp.copy()
            age = 0
            for t in range(n):
                act = actions[t]
                b = _val(act, "bid", ref["bid"])
                br = _val(act, "targeting_breadth", ref["targeting_breadth"])
                cap = min(max(_val(act, "budget_cap", ref["budget_cap"]), 0.0), 100.0)
                if b > 0.0 and abs(b - float(ref["bid"])) <= tol and abs(br - float(ref["targeting_breadth"])) <= tol:
                    age += 1
                    new[t] = min(max(sp[t] + D * (1.0 - math.exp(-age / tau)), 0.0), cap)
                else:
                    age = 0
            if len(new) == n and np.all(np.isfinite(new)):
                res["spend"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_ref_plateau'] = _make_ad_ref_plateau()


# ---- ad_spend_ageblend (PUBLIC_TOP5 W2 candidate): long interior holds settle on the reference-law spend level ----
# Sits right before ad_spend_r6_swap, where out['spend'] is the reach-law spend and out['_ad_spend_r6ref'] the stashed
# reference-law path. On rows outside the reference (bid, breadth) and outside the pulse box, with bid > 0 and the
# reach-law spend below the per-tick cap, spend becomes (1 - w) reach + w ref with w = wmax (1 - exp(-age / tau)), age =
# steps since the action last changed. Fresh-state transients keep the reach law (it fits them); long holds move to the
# reference law, whose steady state matches the only long interior local hold (3.25/60/0.663, 300 steps: truth 21.9,
# reference law 21.5, reach law 23.5). Optional st['gate'] {control: [lo, hi]} limits the rows further. win_rate and conversions are untouched. Any failure returns the incumbent output.
def _make_ad_spend_ageblend():
    import math

    import numpy as np

    def _val(a, c, ref):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        return v if math.isfinite(v) else float(ref)

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            key = str(st.get("src", "_ad_spend_r6ref"))
            if n == 0 or "spend" not in out or key not in out:
                return res
            sp = np.asarray(out["spend"], dtype=float)
            alt = np.asarray(out[key], dtype=float)
            if len(sp) != n or len(alt) != n or not (np.all(np.isfinite(sp)) and np.all(np.isfinite(alt))):
                return res
            ref = st["ref"]
            tol = float(st.get("tol", 1e-6))
            wmax, tau = float(st["wmax"]), float(st["tau"])
            box = st["pulse_box"]
            if not (0.0 <= wmax <= 1.0 and tau >= 1.0):
                return res
            new = sp.copy()
            age = 0
            prev = None
            for t in range(n):
                act = actions[t]
                v = {c: _val(act, c, ref[c]) for c in ref}
                key_t = (v["bid"], v["budget_cap"], v["targeting_breadth"])
                age = age + 1 if key_t == prev else 1
                prev = key_t
                isref = abs(v["bid"] - float(ref["bid"])) <= tol and abs(v["targeting_breadth"] - float(ref["targeting_breadth"])) <= tol
                inbox = all(float(box[c][0]) - tol <= v[c] <= float(box[c][1]) + tol for c in box)
                cap = min(max(v["budget_cap"], 0.0), 100.0)
                if isref or inbox or v["bid"] <= 0.0 or sp[t] >= cap - 1e-9:
                    continue
                if any(not (float(lo) - tol <= v[c] <= float(hi) + tol) for c, (lo, hi) in st.get("gate", {}).items()):
                    continue
                w = wmax * (1.0 - math.exp(-age / tau))
                new[t] = min(max((1.0 - w) * sp[t] + w * alt[t], 0.0), cap)
            if len(new) == n and np.all(np.isfinite(new)):
                res["spend"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_spend_ageblend'] = _make_ad_spend_ageblend()
