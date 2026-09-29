"""L2 v0 forecaster + structure add-on layers (rungs st1/st2). Base: the l2v0 runtime deployed in best_public, unchanged.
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


# ---- PUBLIC_TOP5_PUSH supply_chain lane: sc_clear_fixed (fixed transport clearing time for shipments) ----
# After the last order, conveyors empty in a fixed time that does not grow with the load length (local runs: every
# order-0 hold that followed a load, of 15 to 243 steps, had shipments < 1 by +59 at the latest). Shipments = 0 once
# N_ship order-0 steps with receiving >= RECV_MIN have passed since the last order > 0 (until the next order > 0).
def _make_sc_clear_fixed():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "shipments" not in res:
            return res
        n = len(actions)
        n_ship = int(st.get("N_ship", 62))
        rmin = float(st.get("RECV_MIN", 1.0))
        credit = -1
        mask = np.zeros(n, bool)
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0:
                credit = 0
                continue
            if credit < 0:
                continue
            if recv >= rmin:
                credit += 1
            if credit >= n_ship:
                mask[t] = True
        ship = res["shipments"]
        res["shipments"] = np.where(mask, 0.0, np.where(np.isfinite(ship), ship, 0.0))
        return res
    return apply


_LAYERS["sc_clear_fixed"] = _make_sc_clear_fixed()


# ---- PUBLIC_TOP5_PUSH supply_chain R4 lane: sc_ship_tput (transport throughput floor on shipments while goods are in the pipe) ----
# R4 layer source (exec'd by r4 analysis scripts; r4_b_build.py appends it verbatim to the candidate predict.py): sc_ship_tput.
# Transport throughput floor on shipments while goods are in the pipe. After a load onset (order >= O_MIN) the conveyors deliver
# after a 3-4-step dead time, then at the throughput of the binding stage: the staffed terminal (K_R per unit receiving effort,
# 19.2 at receiving 0.35, 23 at 0.42, 28 at 0.5 on every local pulse), the primary line (K_P per unit production effort; 12-19 at
# production 0.5 once the supplier is empty, E102A/B) or forward transport (F_CAP; 24-34 on every local load with receiving >= 0.75).
# From J0 steps after the onset: shipments = max(shipments, F), F = min(K_R * recv, K_P * prod, F_CAP). After the last order the
# goods already on the conveyors keep arriving for K_POST steps at no less than the last load floor (every local stop: >= 20 for
# 3 steps, then the backlog burst). Every other row and observable unchanged; K_POST 0 = under-load floor only.
def _make_sc_ship_tput():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def floor_path(st, actions):
        n = len(actions)
        fl = np.zeros(n)
        k_r, k_p, f_cap = float(st.get("K_R", 55.0)), float(st.get("K_P", 32.0)), float(st.get("F_CAP", 25.0))
        j0, o_min = int(st.get("J0", 4)), float(st.get("O_MIN", 35.0))
        k_post, f_post_max = int(st.get("K_POST", 0)), float(st.get("F_POST_MAX", 1e9))
        cur, last_f, since = 0, 0.0, 10 ** 9
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            if order <= 0:
                if cur > 0:
                    since = 0
                else:
                    since += 1
                cur = 0
                if since < k_post and last_f > 0:
                    recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
                    fl[t] = min(last_f, k_r * recv, f_post_max)
                continue
            since = 10 ** 9
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            prod = min(max(_nm(a.get("production_effort"), 1.0), 0.0), 1.5)
            f = min(k_r * recv, k_p * prod, f_cap) if order >= o_min else 0.0
            if cur >= j0:
                fl[t] = f
                last_f = f
            else:
                last_f = 0.0
            cur += 1
        return fl

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "shipments" not in res:
            return res
        fl = floor_path(st, actions)
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        res["shipments"] = np.where(fl > 0, np.maximum(ship, fl), ship)
        return res
    return apply


_LAYERS["sc_ship_tput"] = _make_sc_ship_tput()


# ---- PUBLIC_TOP5_PUSH supply_chain R5 lane: sc_sup_hirecv (supplier withdrawal at load onset; staffed terminal drains, unstaffed holds) ----
# R4 layer source (exec'd by r4 analysis scripts; r4_build.py appends it verbatim to the candidate predict.py): sc_sup_hirecv.
# Supplier stock at and after a load onset (order >= O_MIN): the order withdraws its quantity at the onset step, then transport
# throughput, set by receiving effort, governs further withdrawal.
# (1) Staffed terminal (receiving >= R_SUP at onset): S = min(cap, S_pre + P0) - q (from a full supplier it holds there H_FULL
# steps), then transport draws the stock down D per step until empty (production effort < P_HI) or production outruns transport
# and it refills G per step (production effort >= P_HI, after J_G steps). The law stops (base again) after J_MAX load steps, or
# when receiving drops below R_SUP or the order below O_MIN mid-load. After the last order the committed goods come back (+RET,
# per-step returns, when the last production effort >= 0.9) and production refills P_R per step (production effort >= 0.9, else
# base) until the cap, where the layer hands back to the base. Local support: E101A/B, E102A/B, E103L t757-801 (5/5 onsets).
# (2) Unstaffed terminal (receiving < R_P at onset) from a full supplier: S = cap - q, held while the order and receiving stay
# put, for at most J_H steps (base again afterwards). Local support: P1 t101, E103L t101/481/504/652/717/937 (7/7 onsets).
# Replaces inventory_supplier on those rows only; every other row and observable unchanged.
def _make_sc_sup_hirecv():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "inventory_supplier" not in res:
            return res
        sup = np.where(np.isfinite(res["inventory_supplier"]), res["inventory_supplier"], 0.0)
        n = len(actions)
        cap = float(st.get("cap", 361.75))
        r_sup, o_min, p_hi = float(st.get("R_SUP", 1.2)), float(st.get("O_MIN", 35.0)), float(st.get("P_HI", 1.2))
        p0, d, g, j_g = float(st.get("P0", 12.0)), float(st.get("D", 30.0)), float(st.get("G", 6.0)), int(st.get("J_G", 3))
        ret, p_r = [float(x) for x in st.get("RET", [48.0, 48.0, 30.0])], float(st.get("P_R", 11.6))
        h_full, full_tol = int(st.get("H_FULL", 0)), float(st.get("FULL_TOL", 5.0))
        j_max = int(st.get("J_MAX", 10 ** 9))
        r_p, j_h = float(st.get("R_P", 0.0)), int(st.get("J_H", 0))    # low-receiving hold (mode 3); R_P 0 = off
        initial = initial if isinstance(initial, dict) else {}
        s_prev = min(max(_nm(initial.get("inventory_supplier"), sup[0] if n else 0.0), 0.0), cap)
        new = sup.copy()
        mode, s, j, k, last_prod = 0, 0.0, 0, 0, 1.0          # mode 0 = base, 1 = under load, 2 = post-load refill
        hold = 0
        prev_order = 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            prod = min(max(_nm(a.get("production_effort"), 1.0), 0.0), 1.5)
            if order > 0:
                if prev_order <= 0:                           # load onset
                    if recv >= r_sup and order >= o_min:
                        mode, j = 1, 0
                        hold = h_full if s_prev >= cap - full_tol else 0
                        s = max(0.0, min(cap, s_prev + p0) - order)
                    elif recv < r_p and order >= o_min and s_prev >= cap - full_tol and j_h > 0:
                        mode, j, q0 = 3, 0, order
                        s = max(0.0, cap - order)
                    else:
                        mode = 0
                elif mode == 3:
                    j += 1
                    if recv >= r_p or order != q0 or j >= j_h:
                        mode = 0
                elif mode == 1:
                    j += 1
                    if recv < r_sup or order < o_min or j > j_max:
                        mode = 0
                    elif j <= hold:
                        pass
                    elif prod >= p_hi and j >= j_g:
                        s = min(cap, s + g)
                    else:
                        s = max(0.0, s - d)
                else:
                    mode = 0
                last_prod = prod
            else:
                if prev_order > 0 and mode == 3:
                    mode = 0
                if prev_order > 0 and mode == 1:
                    mode, k = 2, 0
                elif mode == 2:
                    k += 1
                if mode == 2 and prod < 0.9:
                    mode = 0
                if mode == 2:
                    step = ret[k] if (k < len(ret) and last_prod >= 0.9) else p_r
                    s = min(cap, s + step)
                    if s >= cap:
                        mode = 0
            prev_order = order
            if mode in (1, 2, 3):
                new[t] = s
            s_prev = new[t]
        res["inventory_supplier"] = np.clip(new, 0.0, cap)
        return res
    return apply


_LAYERS["sc_sup_hirecv"] = _make_sc_sup_hirecv()


# ---- PUBLIC_TOP5_PUSH supply_chain R6 lane: sc_ret_post (post-load retail stock balance: shipments in, demand out) ----
# R6 layer source (exec'd by r5 analysis scripts; r5_build.py appends it verbatim to the candidate predict.py): sc_ret_post.
# Retail stock after the last order: stores sell at the demand rate while the conveyors that are still clearing restock them,
# so retail follows the stock balance R_t = max(0, R_{t-1} + shipments_t - D) on every order-0 step after a load (D = the
# reset-drain demand rate, 27.7 per step on every local order-0 hold), starting from the model's retail at the last load step
# and using the model's own shipments. Local: every post-load hold (E101A/B, E102A/B, E103L incl. t1241-1315) empties the
# store at roughly D per step once transport has cleared; the base instead keeps retail > 0 for up to 80 steps.
# Replaces inventory_retail on those rows only (before the retail scale); every other row and observable unchanged.
def _make_sc_ret_post():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "inventory_retail" not in res or "shipments" not in res:
            return res
        ret = np.where(np.isfinite(res["inventory_retail"]), res["inventory_retail"], 0.0)
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        n = len(actions)
        d, w = float(st.get("D", 27.7)), float(st.get("W", 1.0))
        new = ret.copy()
        seen, r = False, 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            if order > 0:
                seen = True
                r = ret[t]
                continue
            if not seen:
                continue
            r = max(0.0, r + w * ship[t] - d)
            new[t] = r
        res["inventory_retail"] = np.maximum(new, 0.0)
        return res
    return apply


_LAYERS["sc_ret_post"] = _make_sc_ret_post()


# ---- PUBLIC_TOP5_PUSH supply_chain R8 lane: sc_ship_burst (post-load backlog discharge after low-receiving loads) ----
# R8 layer source (exec'd by r7 analysis scripts; r7_build.py appends it verbatim to the candidate predict.py): sc_ship_burst.
# Post-load backlog discharge on shipments. Under a low-receiving load (receiving < R_LOAD, order >= O_MIN, L_MIN to L_MAX steps)
# the staffed terminal passes only ~55 x receiving per step, so the goods the conveyors bring queue at the terminal. When the
# order stops and receiving returns to the staffed level (>= R_POST), the queue discharges: shipments ~29 for 4 steps, ~55 for
# 6 steps, ~40, then the trailing conveyor contents at ~19 and ~13 until clearing (local, every low-receiving kit pulse ending in
# recovery: P1 t160, E103L t671, t951; the model instead decays from ~19). Shipments = max(model, PROFILE[k-1]) on the k-th
# order-0 step after such a load while receiving stays >= R_POST (k <= len(PROFILE)); any new order or receiving drop ends it.
# Every other row and observable unchanged.
def _make_sc_ship_burst():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "shipments" not in res:
            return res
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        n = len(actions)
        prof = [float(x) for x in st.get("PROFILE", [])]
        r_load, r_post = float(st.get("R_LOAD", 0.6)), float(st.get("R_POST", 1.2))
        o_min, l_min, l_max = float(st.get("O_MIN", 35.0)), int(st.get("L_MIN", 10)), int(st.get("L_MAX", 10 ** 9))
        fl = np.zeros(n)
        run, low, k = 0, True, -1
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0:
                if run == 0:
                    low = True
                run += 1
                low = low and order >= o_min and recv < r_load
                k = -1
                continue
            if run > 0:
                k = 0 if (low and l_min <= run <= l_max) else -1
                run = 0
            if k < 0:
                continue
            if recv < r_post:
                k = -1
                continue
            if k < len(prof):
                fl[t] = prof[k]
            k += 1
        res["shipments"] = np.where(fl > 0, np.maximum(ship, fl), ship)
        return res
    return apply


_LAYERS["sc_ship_burst"] = _make_sc_ship_burst()


# ---- PUBLIC_TOP5_PUSH supply_chain W lane: sc_ret_load (retail stock balance on loads that start from an empty store) ----
# When a load starts while the store is empty (final model retail < EPS on the step before the onset), retail is a stock:
# R_t = max(0, R_{t-1} + shipments_t - D(receiving_t) - K * R_{t-1}), from 0 at the onset, using the model's own shipments.
# D(r) = D_LO + (D_HI - D_LO) * clip((r - R_LO) / (R_HI - R_LO), 0, 1): the stores sell ~16 per step while the terminal is
# thinly staffed (pulse loads, receiving 0.35: truth rises ~3 per step from 0 with shipments ~19; P1 t101, E103L t101/t652/
# t937) and ~27.7 at full staffing (E101A/B, E102A/B); K * R is the sales growth with the stock (plateaus in long loads).
# After the last order the same balance continues on order-0 steps (post-load drain seeded from the law instead of the
# model's 0) for at most K_POST steps or until the store is empty. After J_MAX load steps the law hands back to the model:
# output = model + (law - model at hand-back) * exp(-(j - J_MAX) / TAU) for the rest of the load. POST_ONLY (with EPS very
# large, i.e. every load): load rows keep the model and only the post-load balance runs, seeded from the model's last load row. Applied after the retail scale (truth units). Replaces
# inventory_retail on those rows only; every other row and observable unchanged.
def _make_sc_ret_load():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "inventory_retail" not in res or "shipments" not in res:
            return res
        ret = np.where(np.isfinite(res["inventory_retail"]), res["inventory_retail"], 0.0)
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        n = len(actions)
        eps, k = float(st.get("EPS", 1.0)), float(st.get("K", 0.0))
        d_lo, d_hi = float(st.get("D_LO", 16.0)), float(st.get("D_HI", 27.7))
        r_lo, r_hi = float(st.get("R_LO", 0.35)), float(st.get("R_HI", 1.2))
        k_post, j_max, w = int(st.get("K_POST", 0)), int(st.get("J_MAX", 10 ** 9)), float(st.get("W", 1.0))
        r_cap, tau = float(st.get("R_CAP", 1e9)), max(float(st.get("TAU", 20.0)), 1e-6)
        off, jf = 0.0, 0
        post_only = bool(st.get("POST_ONLY", False))
        initial = initial if isinstance(initial, dict) else {}
        r_init = _nm(initial.get("inventory_retail"), 0.0)
        new = ret.copy()
        mode, r, j, kk, prev_order = 0, 0.0, 0, 0, 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0:
                if prev_order <= 0:
                    pre = ret[t - 1] if t > 0 else r_init
                    if pre < eps:
                        mode, r, j = 1, 0.0, 0
                    else:
                        mode = 0
                elif mode == 1:
                    j += 1
                    if j >= j_max:
                        mode, off, jf = 3, r - ret[t - 1], 0
                elif mode == 3:
                    jf += 1
                elif mode == 2:
                    mode = 0
            else:
                if mode == 3:
                    mode = 0
                if prev_order > 0 and mode == 1:
                    mode, kk = 2, 0
                elif mode == 2:
                    kk += 1
                if mode == 2 and (kk >= k_post or r <= 0.0):
                    mode = 0
            prev_order = order
            if mode == 0:
                continue
            if mode == 3:
                new[t] = max(0.0, ret[t] + off * math.exp(-jf / tau))
                continue
            if mode == 1 and post_only:
                r = ret[t]
                continue
            dd = d_lo + (d_hi - d_lo) * min(max((recv - r_lo) / max(r_hi - r_lo, 1e-9), 0.0), 1.0)
            r = min(r_cap, max(0.0, r + ship[t] - dd - k * r))
            new[t] = w * r + (1.0 - w) * ret[t]
        res["inventory_retail"] = np.maximum(new, 0.0)
        return res
    return apply


_LAYERS["sc_ret_load"] = _make_sc_ret_load()
