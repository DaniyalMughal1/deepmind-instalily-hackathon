"""L2 v0 forecaster + structure add-on layers (rungs st1-st6). Base: the l2v0 runtime deployed in best_public, unchanged.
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


# ---- traffic_demand_flow: apply-side code of src/layers/traffic_demand_flow.py, verbatim ----
def _make_traffic_demand_flow():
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
    return apply


_LAYERS['traffic_demand_flow'] = _make_traffic_demand_flow()


# ---- hospital_queue_rdrain: apply-side code of src/layers/hospital_queue_rdrain.py, verbatim ----
def _make_hospital_queue_rdrain():
    import math

    import numpy as np

    KIND = "hospital_queue_rdrain"

    OBS = ("queue",)

    BASE = "best_public_chain"

    CTRL = ("staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity")

    BOUNDS = {"staffing": (1.0, 20.0), "elective_scheduling": (0.0, 20.0), "diagnostic_allocation": (0.1, 0.8),
              "urgent_priority": (0.0, 1.0), "overtime": (0.0, 1.0), "followup_capacity": (0.0, 1.0)}

    REF = {"diagnostic_allocation": 0.4, "elective_scheduling": 0.0, "followup_capacity": 1.0, "overtime": 0.0,
           "staffing": 20.0, "urgent_priority": 0.6}

    R5 = (20.0, 0.0, 0.4, 0.6, 0.0)          # first five controls of r (follow-up ignored)

    CONST = dict(R_TOL=1e-6, Q_ENGAGE=150.0, D_WEIGHT=0.3, DINF_LB="a0", OVERLOAD=True, LOSS="lin", SCALE="train",
                 STARTS=((12.0, 5.0, 20.0, 0.012), (14.0, 7.0, 40.0, 0.010), (11.6, 8.0, 10.0, 0.014)))

    UB = (20.0, 12.0, 200.0, 0.05)

    LB_REST = (0.0, 1.0, 0.0)                # D0, tauD, rho lower bounds (Dinf lower bound from DINF_LB)

    UB_QUAD_RHO = 5e-4                       # sensitivity only (quadratic reneging)

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def controls(actions):
        """(n, 6) controls clipped to the public bounds; missing / non-numeric / NaN -> reference action r."""
        out = np.empty((len(actions), len(CTRL)))
        for i, a in enumerate(actions):
            a = a if isinstance(a, dict) else {}
            for j, c in enumerate(CTRL):
                lo, hi = BOUNDS[c]
                out[i, j] = min(max(_num(a.get(c), REF[c]), lo), hi)
        return out

    def cap_hi(mb, U):
        """mbenv capacity upper bound C_hi(u) = kappa_hi * m(dg) * max(staffing, s_lo) * (1 + overtime)."""
        m = np.minimum(np.maximum(U[:, 2], mb["dg_lo"]), 1.0 - U[:, 2])
        return mb["kappa_hi"] * m * np.maximum(U[:, 0], mb["s_lo"]) * (1.0 + U[:, 4])

    def lower_envelope(mb, U):
        """mbenv's verified lower envelope of the queue (copy of hospital_queue_mbenv.lower_envelope)."""
        n = len(U)
        lo = np.full(n, -np.inf)
        if not mb.get("envelope"):
            return lo
        fl = mb["floor"]
        C = cap_hi(mb, U)
        q = fl
        for t in range(n):
            q = q + mb["a0_lo"] - C[t] - mb["rho_hi"] * max(q - fl, 0.0)
            q = min(max(q, fl), mb["pin_lo"])
            lo[t] = q
        return lo

    def is_r(U, tol):
        return np.all(np.abs(U[:, :5] - np.array(R5)) <= tol, axis=1)

    def law(p, q0, n, floor, cap, a0, loss="lin"):
        """Drain law from q0 for n steps. p = (Dinf, D0, tauD, rho). Returns (Q, D) arrays."""
        Dinf, D0, tauD, rho = (float(v) for v in p)
        Q = np.empty(n)
        D = np.empty(n)
        q = min(max(float(q0), floor), cap)
        quad = loss == "quad"
        for k in range(n):
            dc = Dinf - (Dinf - D0) * math.exp(-k / tauD)
            x = q - floor if q > floor else 0.0
            d = min(dc, a0 + x)
            q = q + a0 - d - rho * (x * x if quad else x)
            q = min(max(q, floor), cap)
            Q[k] = q
            D[k] = d
        return Q, D

    def segments(U, qprev, st):
        """Engaged segments [a, e): r steps (first five controls), a >= 1, qprev(a-1) > Q_ENGAGE, previous action overloaded."""
        n = len(U)
        isr = is_r(U, st["r_tol"])
        C = cap_hi(st["mb"], U)
        out, t = [], 1
        while t < n:
            if isr[t] and not isr[t - 1]:
                e = t
                while e < n and isr[e]:
                    e += 1
                q = qprev(t - 1)
                over = (st["a0"] + U[t - 1, 1] > C[t - 1]) if st["overload"] else True
                if q is not None and math.isfinite(q) and q > st["q_engage"] and over:
                    out.append((t, e))
                t = e
            else:
                t += 1
        return out

    def apply(st, actions, initial, out):
        """Copy of out with only the queue replaced on engaged r segments. Never raises; on any failure returns out."""
        res = dict(out)
        try:
            if not st or not st.get("active"):
                return res
            n = len(actions)
            if n < 2:
                return res
            qc = np.asarray(out["queue"], dtype=float).reshape(-1)
            if len(qc) != n:
                return res
            U = controls(actions)
            sg = segments(U, lambda t: float(qc[t]), st)
            if not sg:
                return res
            fl, cap, a0 = st["floor"], st["cap"], st["a0"]
            lo = lower_envelope(st["mb"], U)
            q = qc.copy()
            p = (st["Dinf"], st["D0"], st["tauD"], st["rho"])
            for a, e in sg:
                Ql, _ = law(p, qc[a - 1], e - a, fl, cap, a0, st.get("loss", "lin"))
                seg = np.maximum(Ql, lo[a:e])
                if not np.all(np.isfinite(seg)):
                    return dict(out)
                q[a:e] = np.minimum(np.maximum(seg, fl), cap)
            res["queue"] = q
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['hospital_queue_rdrain'] = _make_hospital_queue_rdrain()


# ---- wildlife_restart: apply-side code of src/layers/wildlife_restart.py, verbatim ----
def _make_wildlife_restart():
    import json

    import math

    import numpy as np

    KIND = "wildlife_restart"

    OBS = ("prey_north", "prey_south")

    BASE = "best_public_chain"

    CONTROLS = ("hunting_quota", "habitat_protection", "corridor_access")

    FILTER_TAUS = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0)

    RESET_TAUS = (3.0, 10.0, 30.0, 100.0)

    PAIRS = ((0, 0), (0, 3), (2, 2), (2, 4), (3, 3), (4, 4), (1, 5), (5, 5))

    EPS = 1e-9                      # exact-r tolerance (wildlife_rtail.EPS)

    H_DISABLED = 10 ** 9            # wildlife_rtail.H_DISABLED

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

    def _run_length(st, U):
        at_r = np.ones(len(U[0]), bool)
        for c, u in zip(CONTROLS, U):
            at_r &= np.abs(u - st["ref"][c]) <= EPS
        s = np.zeros(len(at_r), int)
        run = 0
        for i, flag in enumerate(at_r):
            run = run + 1 if flag else 0
            s[i] = run
        return s

    def _lam(st, U):
        """l2v0 corridor coordinate: mean over moving controls of (u - r) / (p - r)."""
        lam = np.zeros(len(U[0]))
        k = 0
        for c, u in zip(CONTROLS, U):
            r, p = float(st["r"][c]), float(st["p"][c])
            if abs(p - r) > 1e-12:
                lam += (u - r) / (p - r)
                k += 1
        return lam / max(1, k)

    def _restart_readout(st, lam, reset, first):
        """Prey readout rows first..n-1 with every filter state set to 0 wherever reset (the model's r state)."""
        n = len(lam)
        taus = [float(x) for x in st["filter_taus"]]
        a = [1.0 / x for x in taus]
        m = len(taus)
        F = np.zeros((n - first, m))
        state = [0.0] * m
        for i in range(first, n):
            if reset[i]:
                state = [0.0] * m
            else:
                li = float(lam[i])
                state = [a[j] * li + (1.0 - a[j]) * state[j] for j in range(m)]
            F[i - first] = state
        F = np.clip(F, np.array(st["filt_min"], float), np.array(st["filt_max"], float))
        t = np.arange(first + 1, n + 1, dtype=float)
        cols = [F, np.column_stack([np.exp(-t / float(x)) for x in st["reset_taus"]])]
        if st.get("period"):
            P = float(st["period"])
            cols.append(np.column_stack([f(2 * math.pi * k * t / P) for k in (1, 2) for f in (np.sin, np.cos)]))
        cols.append(np.column_stack([F[:, i] * F[:, j] for i, j in st["pairs"]]))
        X = np.column_stack(cols)
        res = {}
        for o in st["obs_restart"]:
            rd = st["readout"][o]
            Z = (X[:, rd["cols"]] - np.array(rd["mu"], float)) / np.array(rd["sd"], float)
            y = float(rd["intercept"]) + Z @ np.array(rd["beta"], float)
            res[o] = np.clip(y, float(rd["lo"]), float(rd["hi"]))
        return res

    def apply(st, actions, initial, out):
        """Copy of out with prey replaced by the restarted l2v0 readout on post-equilibrium steps. Never raises; on any
        failure or non-finite value returns the incumbent output unchanged."""
        res = dict(out)
        try:
            n = len(actions)
            H = int(st["H"])
            if n == 0 or H >= H_DISABLED or H < 1:
                return res
            H_tail = int(st.get("H_tail", H))
            U = _controls(st, actions)
            s = _run_length(st, U)
            reset = s >= H
            # first verified equilibrium preceded by any non-r step (before it the restarted history equals the real one,
            # so earlier equilibria are exact no-ops and are skipped to keep those rows byte-identical)
            qual = reset & (np.cumsum(s == 0) > 0)
            if not qual.any():
                return res
            first = int(np.argmax(qual))
            idx = np.arange(n)
            change = (idx > first) & (s < H_tail)          # prey: r-hold tails keep rtail's K
            if not change.any():
                return res
            new = _restart_readout(st, _lam(st, U), reset, first)
            for o in st["obs_restart"]:
                base = np.asarray(out[o], float)
                if base.shape != (n,):
                    return dict(out)
                y = np.concatenate([base[:first], new[o]])
                ch = change if o in OBS else (idx > first)  # sensitivity-only non-prey restart: no tail identity
                y = np.where(ch, y, base)
                if not np.all(np.isfinite(y)):
                    return dict(out)
                res[o] = y
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['wildlife_restart'] = _make_wildlife_restart()


# ---- power_grid_tcl: apply-side code of src/layers/power_grid_tcl.py, verbatim ----
def _make_power_grid_tcl():
    import math

    import warnings

    import numpy as np

    KIND = "power_grid_tcl"

    OBS = ("load",)

    BASE = "best_public_chain"

    SYSTEM = "power_grid"

    N_LOADS = 400

    GOLD = 0.6180339887498949

    P_REF = 0.8                                  # reference price of the reset population (kit brief)

    NAMES = ("B", "P", "A", "Em", "beta", "tau_med", "sig_tau", "ko", "rho")

    LO = (50.0, 40.0, 1.05, 1.05, 0.1, 3.0, 0.0, 0.05, 0.3)

    HI = (80.0, 200.0, 8.0, 12.0, 6.0, 120.0, 1.2, 1.0, 0.98)

    DE_SEED, DE_POPSIZE, DE_MAXITER = 0, 15, 600

    MIN_ROWS = 50

    PRICE, LOAD = "price_signal", "load"

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _price(st, actions):
        lo, hi = st["bounds"]
        ref = st["ref"]
        out = np.empty(len(actions), dtype=float)
        for i, a in enumerate(actions):
            v = a.get(PRICE, ref) if isinstance(a, dict) else ref
            out[i] = min(max(_num(v, ref), lo), hi)
        return out

    def _ppf(q):
        """Standard normal quantile (Acklam's rational approximation, |err| < 1.2e-9); numpy only."""
        a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
             -3.066479806614716e+01, 2.506628277459239e+00)
        b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
             -1.328068155288572e+01)
        c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
             4.374664141464968e+00, 2.938163982698783e+00)
        d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
        q = np.asarray(q, float)
        out = np.empty_like(q)
        lo, hi = q < 0.02425, q > 1 - 0.02425
        mid = ~(lo | hi)
        r = q[mid] - 0.5
        s = r * r
        out[mid] = ((((((a[0] * s + a[1]) * s + a[2]) * s + a[3]) * s + a[4]) * s + a[5]) * r /
                    (((((b[0] * s + b[1]) * s + b[2]) * s + b[3]) * s + b[4]) * s + 1))
        for m, sign, qq in ((lo, 1.0, q[lo]), (hi, -1.0, 1 - q[hi])):
            t = np.sqrt(-2 * np.log(qq))
            out[m] = sign * ((((((c[0] * t + c[1]) * t + c[2]) * t + c[3]) * t + c[4]) * t + c[5]) /
                             ((((d[0] * t + d[1]) * t + d[2]) * t + d[3]) * t + 1))
        return out

    def _population(A, E, tau_med, sig_tau, n):
        """Reset population for parameter arrays of shape (S,): tau, x, on of shape (S, n)."""
        z = _ppf((np.arange(n) + 0.5) / n)[None, :]
        tau = tau_med[:, None] * np.exp(sig_tau[:, None] * z)
        t_off = tau * np.log((A + 1.0) / (A - 1.0))[:, None]           # warm from -1 to +1 towards A (s = 0)
        t_on = tau * np.log((1.0 - E) / (-1.0 - E))[:, None]            # cool from +1 to -1 towards E = -Em
        ph = ((np.arange(n) * GOLD) % 1.0)[None, :] * (t_off + t_on)
        off = ph < t_off
        Ac, Ec = A[:, None], E[:, None]
        x = np.where(off, Ac + (-1.0 - Ac) * np.exp(-ph / tau), Ec + (1.0 - Ec) * np.exp(-(ph - t_off) / tau))
        return tau, x, ~off

    def simulate(th, price, L0, n_loads=N_LOADS):
        """Single parameter set th (9,), price sequence (clipped), L0 float or None. Returns (T,). Same element-wise
        arithmetic as simulate_batch (bit-identical), written 1-D for speed."""
        B, P, A, Em, beta, tau_med, sig_tau, ko, rho = (float(v) for v in th)
        E = -Em
        tau, x, on = (v[0] for v in _population(np.array([A]), np.array([E]), np.array([tau_med]), np.array([sig_tau]),
                                                  n_loads))
        a = np.exp(-1.0 / tau)
        c1, c2 = (1.0 - a) * A, (1.0 - a) * (A - E)
        zero = np.zeros(n_loads)
        Lref = B + P * (np.count_nonzero(on) / n_loads)
        F = Lref
        D = (min(max(float(L0), B), B + P) - Lref) if L0 is not None else 0.0
        T = len(price)
        out = np.empty(T)
        for t in range(T):
            s = beta * (float(price[t]) - P_REF)
            x = x * a + c1 - np.where(on, c2, zero)
            on = np.where(on, x > s - 1.0, x >= s + 1.0)
            F += ko * (B + P * (np.count_nonzero(on) / n_loads) - F)
            D *= rho
            out[t] = F + D
        return out

    def _valid(th):
        th = np.asarray(th, float)
        return bool(th.shape == (9,) and np.all(np.isfinite(th)) and np.all(th >= np.array(LO) - 1e-12)
                    and np.all(th <= np.array(HI) + 1e-12))

    def _L0(initial):
        v = initial.get(LOAD) if isinstance(initial, dict) else None
        x = _num(v, float("nan"))
        return x if math.isfinite(x) else None

    def apply(st, actions, initial, out):
        """Copy of out with load replaced by the TCL population path. Never raises; incumbent output on any failure."""
        new = dict(out)
        try:
            if not isinstance(st, dict) or not st.get("active") or not _valid(st.get("theta")):
                return new
            actions = list(actions) if actions is not None else []
            n = len(actions)
            if n == 0:
                return new
            path = simulate(st["theta"], _price(st, actions), _L0(initial), int(st.get("n_loads", N_LOADS)))
            if len(path) == n and np.all(np.isfinite(path)):
                new[LOAD] = np.maximum(path, 0.0)
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS['power_grid_tcl'] = _make_power_grid_tcl()


# ---- market_price_desat: apply-side code of src/layers/market_price_desat.py, verbatim ----
def _make_market_price_desat():
    import math

    import numpy as np

    KIND = "market_price_desat"

    OBS = ("price",)

    BASE = "best_public_chain"

    CONTROLS = ("interest_rate", "transaction_tax")

    IR_P, TAX_P = 0.1, 0.05          # pulse levels (corridor normalisers)

    TAU = 100.0                       # correction time constant (pre-declared: the incumbent readout's own tau-100 filter)

    GRID_N = 101                      # lam grid for the incumbent's static curve

    HOLD_N = 4000                     # synthetic hold length for P_inc

    HOLD_LAST = 300                   # P_inc = mean over the last 300 steps of the hold

    HOLD_U_MAX = 0.2                  # qualifying interior hold: |u| <= 0.2

    HOLD_LAM = (0.1, 0.9)             #                           0.1 <= lam <= 0.9

    HOLD_MIN = 100                    #                           >= 100 constant steps inside the training rows

    S_MAX_MULT = 3.0                  # s searched on [s_lin, 3 s_lin]

    S_STEP = 1e-3                     # grid step for s (deterministic)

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

    def _coords(st, actions):
        a = _control(st, actions, "interest_rate") / st["ir_p"]
        b = _control(st, actions, "transaction_tax") / st["tax_p"]
        lam = np.clip(0.5 * (a + b), 0.0, 1.0)
        u = a - b
        w = np.clip(1.0 - np.abs(u), 0.0, 1.0)
        return lam, u, w

    def _ema(x, tau, x0=0.0):
        out, d = np.empty(len(x)), float(x0)
        k = 1.0 / tau
        for i, v in enumerate(x):
            d += (v - d) * k
            out[i] = d
        return out

    def correction(st, actions):
        lam, u, w = _coords(st, actions)
        if st.get("weight", "fade") == "none":
            w = np.ones(len(lam))
        elif st.get("weight") == "gate02":
            w = (np.abs(u) <= 0.2).astype(float)
        g = w * np.interp(lam, np.asarray(st["grid"], float), np.asarray(st["G"], float))
        return _ema(g, float(st["tau"]))

    def apply(st, actions, initial, out):
        """Copy of `out` with only 'price' replaced. Never raises; on any failure the incumbent price is kept."""
        new = dict(out) if isinstance(out, dict) else {}
        try:
            n = len(actions)
            price = new.get("price")
            if n == 0 or price is None:
                return new
            p = np.asarray(price, dtype=float)
            if p.shape != (n,) or not np.all(np.isfinite(p)):
                return new
            acts = [a if isinstance(a, dict) else {} for a in actions]
            d = correction(st, acts)
            q = np.clip(p + d, st["lo"], st["hi"])
            if len(q) == n and np.all(np.isfinite(q)):
                new["price"] = q
        except Exception:
            pass
        return new
    return apply


_LAYERS['market_price_desat'] = _make_market_price_desat()


# ---- traffic_speed_load_ovg: apply-side code of the Shadow lane structure/r6/sat/traffic_speed_load/layer.py + overload-recency guard (ov_win) ----
def _make_traffic_speed_load_ovg():
    import math

    import numpy as np

    KIND = "traffic_speed_load"
    OBS = ("speed_a", "speed_b")
    BASE = "best_public_chain"

    D0_W1 = 77.66832954156096           # W1 block C window (t1251-1260): admitted demand at toll 0 (held constant)
    D5_DEPLOY = 23.424186302927225      # st4 traffic_demand_flow D5 (all data/runs rows; E102B toll-5 hold)
    KAPPA_DEPLOY = 51.537652363048075   # st4 traffic_demand_flow kappa (P1 p hold, route a flow / green share)
    K_HOLD = 25                         # steps of constant action before a hold is steady (traffic_demand_flow K)
    ROUTE_GUARD = 0.9                   # q/2 <= 0.9 * kappa * min(signal, 1 - signal)
    Q2_MIN = 3.0                        # lowest fitted route-hold f = 3.63
    Q2_MAX_SAFE = 13.0                  # pre-W2 safe domain (largest fitted f = 13.13)
    Q2_MAX_EXT = 17.5                   # extended domain, deployed after the sealed W2 PASS
    V_LO, V_HI = 0.0, 49.3              # written speed clip
    TOLL_MAX = 5.0
    CONST_TOL = 1e-9
    RAMP_EPS = 1e-9
    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    FIT_G1 = (39.04833560801663, -0.5050871371974668)       # law_fit.json fits.FIT_G1 (a, b)
    FIT_PRE = (39.84814022981446, -0.7273208603044644)      # law_fit.json fits.FIT_PRE (a, b)
    FIT_DEPLOY = (39.31717070275521, -0.6048293664696031)   # law_fit.json fits.FIT_DEPLOY (a, b)
    FITS = {"G1": ("FIT_G1", FIT_G1), "PRE": ("FIT_PRE", FIT_PRE), "DEPLOY": ("FIT_DEPLOY", FIT_DEPLOY)}


    # ---- apply side (numpy + math only)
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


    def _positive(v):
        """float(v) if finite and > 0, else None."""
        x = _num(v, math.nan)
        return x if x > 0 else None


    def qualifying(st, A):
        """(mask, q2) for a clipped action matrix A (n x 6); q2 = q / 2 = ramp * D(toll) / 2 per route."""
        ctl = list(st.get("controls", CONTROLS))
        ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
        d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
        t = np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX
        q = ramp * (d0 * (d5 / d0) ** t)
        since = _since_change(A, CONST_TOL)
        q2 = q / 2.0
        m = (ramp > RAMP_EPS) & (since >= int(st["K"])) & (q2 <= float(st["route_guard_frac"]) * kappa * np.minimum(sig, 1.0 - sig))
        m &= (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"]))
        ov_win = st.get("ov_win")
        if ov_win is not None and len(q2):
            # overload-recency guard: a loaded hold entered from an overloaded state first drains its queue
            over = (ramp > RAMP_EPS) & ((q2 > kappa * np.minimum(sig, 1.0 - sig)) | (q2 > float(st.get("ov_q2", st["q2_max"]))))
            idx = np.where(over, np.arange(len(q2)), -10 ** 9)
            m &= (np.arange(len(q2)) - np.maximum.accumulate(idx)) >= int(ov_win)
        return m, q2


    def apply(st, actions, initial, out):
        """Copy of out with speed_a / speed_b replaced on qualifying steps; every other entry (flow_a, flow_b) is the very
        same object as in out. Never raises: on any failure, a disabled or inert block, a shape mismatch or a non-finite
        written value the incoming output is returned unchanged."""
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            if _positive(st.get("D0")) is None or _positive(st.get("D5")) is None or _positive(st.get("kappa")) is None:
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n == 0:
                return res
            base = {}
            for o in OBS:
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                base[o] = b
            A = _matrix(st, acts)
            m, q2 = qualifying(st, A)
            if not m.any():
                return res
            v = np.clip(float(st["a"]) + float(st["b"]) * q2, float(st["v_lo"]), float(st["v_hi"]))
            if not np.all(np.isfinite(v[m])):
                return res
            for o in OBS:
                res[o] = np.where(m, v, base[o])
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_speed_load_ovg'] = _make_traffic_speed_load_ovg()


# ---- traffic_route_starve: PUBLIC_TOP5 R4 per-route min(demand, green-share capacity) on route-starved settled holds ----
# Source of truth: public_top5/analysis/traffic/r4_starve_layer.py (appended verbatim to the candidate predict.py).
# On a settled hold (>= K steps since the last action change, ramp > 0) where exactly one route x is over its own
# green-share capacity (q/2 > kappa * share_x, share_a = signal, share_b = 1 - signal) and the other route y is not:
#   flow_x  = cap_frac * kappa * share_x                      (the starved route passes its capacity)
#   flow_y  = q/2                   if q/2 <= q2_other_max    (the other route passes its demand)
#   speed_y = a + b * q/2 (TR-S1)   if q2_min <= q/2 <= q2_max, q/2 <= route_guard_frac * kappa * share_y and
#                                   >= ov_win steps since route y was last over (q/2 > kappa * share_y or q/2 > ov_q2)
# q = ramp * D0 * (D5 / D0) ** (toll / 5) (traffic_demand_flow exp form). speed_x and every other step are unchanged.
def _make_traffic_route_starve():
    import math

    import numpy as np

    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    RAMP_EPS = 1e-9
    CONST_TOL = 1e-9
    TOLL_MAX = 5.0

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _matrix(st, actions):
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

    def _since_true(mask):
        n = len(mask)
        idx = np.where(mask, np.arange(n), -10 ** 9)
        return np.arange(n) - np.maximum.accumulate(idx) if n else np.zeros(0)

    def masks(st, A):
        ctl = list(st.get("controls", CONTROLS))
        ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
        d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
        q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
        n = len(A)
        chg = np.ones(n, bool)
        if n > 1:
            chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > CONST_TOL, axis=1)
        idx = np.where(chg, np.arange(n), 0)
        since = np.arange(n) - np.maximum.accumulate(idx)
        on = (ramp > RAMP_EPS) & (since >= int(st["K"]))
        share = {"a": sig, "b": 1.0 - sig}
        ov = {k: (ramp > RAMP_EPS) & (q2 > kappa * share[k]) for k in "ab"}
        return on, q2, share, ov

    def apply(st, actions, initial, out):
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n == 0:
                return res
            cur = {}
            for o in ("flow_a", "flow_b", "speed_a", "speed_b"):
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            A = _matrix(st, acts)
            on, q2, share, ov = masks(st, A)
            kappa = float(st["kappa"])
            parts = set(st.get("parts", ("flow_starved", "flow_other", "speed_other")))
            vlaw = np.clip(float(st["a"]) + float(st["b"]) * q2, float(st["v_lo"]), float(st["v_hi"]))
            for x, y in (("a", "b"), ("b", "a")):
                m = on & ov[x] & ~ov[y]
                if not m.any():
                    continue
                if "flow_starved" in parts:
                    cur["flow_" + x] = np.where(m, float(st["cap_frac"]) * kappa * share[x], cur["flow_" + x])
                if "flow_other" in parts:
                    cur["flow_" + y] = np.where(m & (q2 <= float(st["q2_other_max"])), q2, cur["flow_" + y])
                if "speed_other" in parts:
                    over_y = ov[y] | ((q2 > float(st["ov_q2"])) & (A[:, list(st.get("controls", CONTROLS)).index("ramp_metering")] > RAMP_EPS))
                    my = m & (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"])) \
                        & (q2 <= float(st["route_guard_frac"]) * kappa * share[y]) & (_since_true(over_y) >= int(st["ov_win"]))
                    cur["speed_" + y] = np.where(my, vlaw, cur["speed_" + y])
            if all(np.all(np.isfinite(v)) for v in cur.values()):
                for o, v in cur.items():
                    if not np.array_equal(v, np.asarray(out[o], float)):
                        res[o] = v
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_route_starve'] = _make_traffic_route_starve()


# ---- traffic_hold_relax: PUBLIC_TOP5 R4 transit-lag relaxation between modelled steady states ----
# Source of truth: public_top5/analysis/traffic/r4_relax_layer.py (appended verbatim to the candidate predict.py).
# A constant-action hold whose action is TR-S1-qualifying (ramp > 0, 3 <= q/2 <= 17.5, q/2 <= 0.9 kappa min(s, 1 - s),
# >= ov_win steps since the last overloaded step) has a modelled steady state: speed a + b q/2 (TR-S1 law) and flow
# q/2 per route (traffic_demand_flow). A ramp == 0 run that starts right after such a step has the empty steady state
# (flow 0, speed v_empty). Between two modelled states the network moves with a transit lag and then relaxes:
#   x(s) = x_end + (x_start - x_end) * h(s),  h(s) = 1 for s < lag, exp(-(s - lag) / tau) after,
# s = steps since the hold (or ramp == 0 run) began, x_start = this layer's own output at the step before (the chain's
# output there), or the empty-network reset state for a hold that starts at step 0 (speed reporting filter from the
# initial reading toward v_empty). Loaded holds are written for s < K only (TR-S1 / demand_flow own s >= K); ramp == 0
# runs are written for their whole length. Parts: "speed_load", "flow_load", "drain" (each optional).
def _make_traffic_hold_relax():
    import math

    import numpy as np

    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    RAMP_EPS = 1e-9
    CONST_TOL = 1e-9
    TOLL_MAX = 5.0

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _matrix(st, actions):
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

    def _h(s, lag, tau):
        s = np.asarray(s, float)
        return np.where(s < lag, 1.0, np.exp(-np.maximum(s - lag, 0.0) / max(float(tau), 1e-6)))

    def masks(st, A):
        ctl = list(st.get("controls", CONTROLS))
        ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
        d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
        q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
        g = np.minimum(sig, 1.0 - sig)
        n = len(A)
        over = (ramp > RAMP_EPS) & ((q2 > kappa * g) | (q2 > float(st["ov_q2"])))
        idx = np.where(over, np.arange(n), -10 ** 9)
        so = np.arange(n) - np.maximum.accumulate(idx) if n else np.zeros(0)
        Q = (ramp > RAMP_EPS) & (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"])) \
            & (q2 <= float(st["route_guard_frac"]) * kappa * g) & (so >= int(st["ov_win"]))
        chg = np.ones(n, bool)
        if n > 1:
            chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > CONST_TOL, axis=1)
        return Q, q2, ramp <= RAMP_EPS, chg

    def apply(st, actions, initial, out):
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n == 0:
                return res
            names = ("flow_a", "flow_b", "speed_a", "speed_b")
            cur = {}
            for o in names:
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            parts = set(st.get("parts", ("speed_load",)))
            A = _matrix(st, acts)
            Q, q2, empty, chg = masks(st, A)
            K = int(st["K"])
            vlaw = np.clip(float(st["a"]) + float(st["b"]) * q2, float(st["v_lo"]), float(st["v_hi"]))
            vemp = {"speed_a": float(st["v_empty"]["a"]), "speed_b": float(st["v_empty"]["b"])}
            init = initial if isinstance(initial, dict) else {}
            starts = np.where(chg)[0]
            ends = np.r_[starts[1:], n]
            # iterate holds in time order; ramp == 0 runs after a Q step are handled as one drain run
            k = 0
            while k < len(starts):
                s0, e = int(starts[k]), int(ends[k])
                if Q[s0]:
                    m = min(e - s0, K)
                    s = np.arange(m)
                    if "speed_load" in parts:
                        for o in ("speed_a", "speed_b"):
                            if s0 > 0:
                                u = np.full(m, cur[o][s0 - 1])
                                hv = _h(s, float(st["lag_v"]), float(st["tau_v"]))
                            else:
                                v0 = _num(init.get(o), vemp[o])
                                u = vemp[o] + (v0 - vemp[o]) * np.exp(-(s + 1.0) / float(st["tau_r"]))
                                hv = _h(s, float(st["lag_v0"]), float(st["tau_v"]))
                            cur[o][s0:s0 + m] = vlaw[s0] + (u - vlaw[s0]) * hv
                    if "flow_load" in parts:
                        hf = _h(s, float(st["lag_f"]), float(st["tau_f"]))
                        for o in ("flow_a", "flow_b"):
                            f0 = cur[o][s0 - 1] if s0 > 0 else 0.0
                            cur[o][s0:s0 + m] = q2[s0] + (f0 - q2[s0]) * hf
                    k += 1
                    continue
                if "drain" in parts and empty[s0] and s0 > 0 and Q[s0 - 1]:
                    j = k
                    while j + 1 < len(starts) and empty[starts[j + 1]]:
                        j += 1
                    e = int(ends[j])
                    s = np.arange(e - s0)
                    hv = _h(s, float(st["lag_vd"]), float(st["tau_vd"]))
                    hf = _h(s, float(st["lag_fd"]), float(st["tau_fd"]))
                    for o in ("speed_a", "speed_b"):
                        v0 = cur[o][s0 - 1]
                        cur[o][s0:e] = vemp[o] + (v0 - vemp[o]) * hv
                    for o in ("flow_a", "flow_b"):
                        cur[o][s0:e] = cur[o][s0 - 1] * hf
                    k = j + 1
                    continue
                k += 1
            lo_v, hi_v = float(st["v_lo"]), float(st["v_hi"])
            for o in ("speed_a", "speed_b"):
                cur[o] = np.clip(cur[o], lo_v, hi_v)
            for o in ("flow_a", "flow_b"):
                cur[o] = np.maximum(cur[o], 0.0)
            if all(np.all(np.isfinite(cur[o])) for o in names):
                for o in names:
                    if not np.array_equal(cur[o], np.asarray(out[o], float)):
                        res[o] = cur[o]
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_hold_relax'] = _make_traffic_hold_relax()


# ---- traffic_over_drain: PUBLIC_TOP5 R8/R9 per-route free-flow recovery in ramp == 0 runs after OVERLOADED loads ----
# Source of truth: public_top5/analysis/traffic/r9_overdrain_layer.py (appended verbatim to the candidate predict.py).
# traffic_hold_relax ('drain') and traffic_drain_free only write ramp == 0 runs that follow a NON-overloaded load.  After an
# overloaded load (q/2 > kappa min(s, 1 - s) or q/2 > ov_q2) the network discharges a queue first.  Local truth (P1 t161,
# E103L t524 / t589, E101A t26): the route that was NOT over its own green-share capacity at the last loaded step
# (q/2 <= kappa share_x) empties after ~20-24 reference-share drain steps (flow exactly 0 from there) and its speed then
# rises with the speed-report filter (tau ~3.5) to the empty-network level v_empty (48.8-49.0 in 4/4 events), while the
# over-capacity route keeps discharging for 25-36+ steps and settles at a history-dependent plateau (42.2 / 46.4).
# Drain clock per route: c_x(s) = sum_{j <= s} min(1, share_x / 0.5) over the run (share at drain time, the gate's credit).
# Part 'fast' (route not over capacity at the last loaded step), from the first step with c_x >= c_on:
#     speed_x = v_empty_x + (x0 - v_empty_x) exp(-(c_x - c_on + 1) / tau),   x0 = chain speed at the step before;
#     flow_x = 0 once c_x >= c_flow.
# Part 'slow' (route over capacity), optional: flow_x = 0 once c_x >= c_flow_s; speed_x -> plateau p_s once c_x >= c_on_s.
def _make_traffic_over_drain():
    import math

    import numpy as np

    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    RAMP_EPS = 1e-9
    TOLL_MAX = 5.0

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _matrix(st, actions):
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

    def apply(st, actions, initial, out):
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n < 2:
                return res
            names = ("flow_a", "flow_b", "speed_a", "speed_b")
            cur = {}
            for o in names:
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            parts = set(st.get("parts", ("fast",)))
            A = _matrix(st, acts)
            ctl = list(st.get("controls", CONTROLS))
            ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
            d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
            q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
            g = np.minimum(sig, 1.0 - sig)
            loaded = ramp > RAMP_EPS
            over = loaded & ((q2 > kappa * g) | (q2 > float(st["ov_q2"])))
            share = {"a": sig, "b": 1.0 - sig}
            g_ref = float(st.get("g_ref", 0.5))
            vemp = {"a": float(st["v_empty"]["a"]), "b": float(st["v_empty"]["b"])}
            c_on, c_fl, tau = float(st["c_on"]), float(st["c_flow"]), max(float(st["tau"]), 1e-6)
            c_on_s, c_fl_s = float(st.get("c_on_s", 1e9)), float(st.get("c_flow_s", 1e9))
            p_s = st.get("p_s")
            empty = ~loaded
            t = 1
            while t < n:
                if empty[t] and not empty[t - 1]:
                    e = t
                    while e < n and empty[e]:
                        e += 1
                    if over[t - 1]:
                        for k in ("a", "b"):
                            fo, so = "flow_" + k, "speed_" + k
                            clk = np.cumsum(np.minimum(1.0, np.maximum(share[k][t:e], 0.0) / g_ref))
                            fast = q2[t - 1] <= kappa * share[k][t - 1]
                            if fast and "fast" in parts:
                                on = np.where(clk >= c_on)[0]
                                if len(on):
                                    i0 = t + int(on[0])
                                    x0 = cur[so][i0 - 1]
                                    cc = clk[i0 - t:]
                                    cur[so][i0:e] = vemp[k] + (x0 - vemp[k]) * np.exp(-(cc - c_on + 1.0) / tau)
                                fz = np.where(clk >= c_fl)[0]
                                if len(fz):
                                    cur[fo][t + int(fz[0]):e] = 0.0
                            if (not fast) and "slow" in parts:
                                fz = np.where(clk >= c_fl_s)[0]
                                if len(fz):
                                    cur[fo][t + int(fz[0]):e] = 0.0
                                if p_s is not None:
                                    on = np.where(clk >= c_on_s)[0]
                                    if len(on):
                                        i0 = t + int(on[0])
                                        x0 = cur[so][i0 - 1]
                                        cc = clk[i0 - t:]
                                        cur[so][i0:e] = float(p_s) + (x0 - float(p_s)) * np.exp(-(cc - c_on_s + 1.0) / tau)
                    t = e
                    continue
                t += 1
            lo_v, hi_v = float(st["v_lo"]), float(st["v_hi"])
            for o in ("speed_a", "speed_b"):
                cur[o] = np.clip(cur[o], lo_v, hi_v)
            for o in ("flow_a", "flow_b"):
                cur[o] = np.maximum(cur[o], 0.0)
            if all(np.all(np.isfinite(cur[o])) for o in names):
                for o in names:
                    if not np.array_equal(cur[o], np.asarray(out[o], float)):
                        res[o] = cur[o]
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_over_drain'] = _make_traffic_over_drain()


# ---- traffic_drain_free: PUBLIC_TOP5 R8 free-flow drain after non-overloaded loads that are not TR-S1-qualifying ----
# Source of truth: public_top5/analysis/traffic/r8_drainfree_layer.py (appended verbatim to the candidate predict.py).
# A ramp == 0 run (consecutive closed holds, any other controls) that starts right after a loaded step (ramp > 0) that is
# NOT overloaded (q/2 <= kappa min(s, 1 - s) and q/2 <= ov_q2) empties the network with no persistent front, so both
# routes return to the empty-network speed v_empty (the fresh-reset level) and flows fall to 0:
#   speed_x(s) = v_empty_x + (v_x(start) - v_empty_x) h(s; lag_vd, tau_vd),  flow_x(s) = f_x(start) h(s; lag_fd, tau_fd)
#   h(s) = 1 for s < lag, exp(-(s - lag) / tau) after;  x(start) = the chain's output at the step before the run.
# skip_q = true leaves runs after TR-S1-qualifying steps (3 <= q/2 <= 17.5, q/2 <= 0.9 kappa min(s, 1 - s), >= ov_win
# steps since the last overload) to traffic_hold_relax's 'drain' part (same law), so this layer only adds the other
# non-overloaded triggers: light loads (q/2 < 3), loads within ov_win steps of an overload, the kappa guard band.
# Runs after overloaded steps (pulse drains: slow discharge, lower route-a plateau) are never written.
def _make_traffic_drain_free():
    import math

    import numpy as np

    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    RAMP_EPS = 1e-9
    CONST_TOL = 1e-9
    TOLL_MAX = 5.0

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _matrix(st, actions):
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

    def _h(s, lag, tau):
        s = np.asarray(s, float)
        return np.where(s < lag, 1.0, np.exp(-np.maximum(s - lag, 0.0) / max(float(tau), 1e-6)))

    def apply(st, actions, initial, out):
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n < 2:
                return res
            names = ("flow_a", "flow_b", "speed_a", "speed_b")
            cur = {}
            for o in names:
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            A = _matrix(st, acts)
            ctl = list(st.get("controls", CONTROLS))
            ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
            d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
            q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
            g = np.minimum(sig, 1.0 - sig)
            loaded = ramp > RAMP_EPS
            over = loaded & ((q2 > kappa * g) | (q2 > float(st["ov_q2"])))
            idx = np.where(over, np.arange(n), -10 ** 9)
            so = np.arange(n) - np.maximum.accumulate(idx)
            Q = loaded & (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"])) \
                & (q2 <= float(st["route_guard_frac"]) * kappa * g) & (so >= int(st["ov_win"]))
            trig = loaded & ~over
            if st.get("skip_q", True):
                trig = trig & ~Q
            trig = trig & (so >= int(st.get("min_so", 0)))
            empty = ~loaded
            vemp = {"speed_a": float(st["v_empty"]["a"]), "speed_b": float(st["v_empty"]["b"])}
            t = 1
            while t < n:
                if empty[t] and not empty[t - 1]:
                    e = t
                    while e < n and empty[e]:
                        e += 1
                    if trig[t - 1]:
                        s = np.arange(e - t)
                        hv = _h(s, float(st["lag_vd"]), float(st["tau_vd"]))
                        hf = _h(s, float(st["lag_fd"]), float(st["tau_fd"]))
                        for o in ("speed_a", "speed_b"):
                            v0 = cur[o][t - 1]
                            cur[o][t:e] = vemp[o] + (v0 - vemp[o]) * hv
                        for o in ("flow_a", "flow_b"):
                            cur[o][t:e] = cur[o][t - 1] * hf
                    t = e
                    continue
                t += 1
            lo_v, hi_v = float(st["v_lo"]), float(st["v_hi"])
            for o in ("speed_a", "speed_b"):
                cur[o] = np.clip(cur[o], lo_v, hi_v)
            for o in ("flow_a", "flow_b"):
                cur[o] = np.maximum(cur[o], 0.0)
            if all(np.all(np.isfinite(cur[o])) for o in names):
                for o in names:
                    if not np.array_equal(cur[o], np.asarray(out[o], float)):
                        res[o] = cur[o]
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_drain_free'] = _make_traffic_drain_free()
