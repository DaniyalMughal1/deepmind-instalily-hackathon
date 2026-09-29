"""L2 v0 forecaster + structure add-on layers (rungs st1-st4). Base: the l2v0 runtime deployed in best_public, unchanged.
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


# ---- wildlife_gated_qh: apply-side code of src/layers/wildlife_gated_qh.py, verbatim ----
def _make_wildlife_gated_qh():
    import math

    import numpy as np

    KIND = "wildlife_gated_qh"
    OBS = ("prey_north", "prey_south")
    BASE = "best_public_chain"
    CONTROLS = ("hunting_quota", "habitat_protection", "corridor_access")
    PNAMES = ("r", "theta", "e", "kh", "dh", "dc", "fl")
    Q_MIN = 5.0                # gate: hunting_quota >= 5
    KNIFE_HALF = 0.2           # sealed knife-edge band: |q - gmax_o| < 0.2 keeps the incumbent
    BAND_Q_HI = 6.9            # DROP_BAND scope: 5 <= q < 6.9 and h >= 0.9
    BAND_H_MIN = 0.9
    T_MIN = 100                # incumbent kept on rows with 1-based t < 100
    TOL = 1e-12
    LO = (0.02, 0.2, 0.02, 0.0, 0.0, 0.0, 5.0)     # parameter bounds (r, theta, e, kh, dh, dc, fl)
    HI = (1.5, 5.0, 1.0, 0.8, 0.3, 0.3, 12.0)


    # ---- apply side (numpy + math only)
    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default


    def controls(st, actions):
        """Per-control arrays, clipped to the bounds; missing / NaN / non-numeric -> reference r (as wildlife_rtail)."""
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


    def drop_band_for(st, o):
        """Per-region drop_band flag: st["drop_band"] is {prey_o: bool} (a bare bool applies to both regions)."""
        db = st.get("drop_band", False)
        if isinstance(db, dict):
            return bool(db.get(o, False))
        return bool(db)


    def gate_mask(st, actions, o, U=None):
        """Per-region gate (before the t >= 100 output rule)."""
        q, h, _ = U if U is not None else controls(st, actions)
        m = q >= Q_MIN - TOL
        m &= ~(np.abs(q - float(st["gmax"][o])) < KNIFE_HALF)
        if drop_band_for(st, o):
            m &= ~((q >= Q_MIN - TOL) & (q < BAND_Q_HI) & (h >= BAND_H_MIN - TOL))
        return m


    def step(x, q, h, c, p, K):
        ke = K * (1.0 - p["kh"] * (1.0 - h))
        xr = max(x, 0.0) / ke
        g = p["r"] * x * (1.0 - xr ** p["theta"])
        return max(p["fl"], x + g - min(q, p["e"] * x) - p["dh"] * (1.0 - h) * x - p["dc"] * c * x)


    def _valid(p, K):
        try:
            v = [float(p[k]) for k in PNAMES] + [float(K)]
        except (KeyError, TypeError, ValueError):
            return False
        if not all(math.isfinite(x) for x in v):
            return False
        return all(LO[i] - 1e-9 <= v[i] <= HI[i] + 1e-9 for i in range(7)) and v[7] > 0.0


    def apply(st, actions, initial, out):
        """Copy of out with prey replaced on gated rows (t >= 100) by the block re-entry law. Never raises; on any failure
        or non-finite value returns the incoming output unchanged."""
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            n = len(actions)
            if n == 0:
                return res
            U = controls(st, actions)
            q, h, c = U
            tmask = (np.arange(n) + 1) >= T_MIN
            init = initial if isinstance(initial, dict) else {}
            for o in OBS:
                p, K = st["params"][o], st["K"][o]
                if not _valid(p, K):
                    return dict(out)
                p = {k: float(p[k]) for k in PNAMES}
                K = float(K)
                m = gate_mask(st, actions, o, U)
                if not m.any():
                    continue
                base = np.asarray(out[o], float)
                if base.shape != (n,):
                    return dict(out)
                y = base.copy()
                x = None
                for i in range(n):
                    if m[i]:
                        if x is None:
                            if i > 0:
                                x = float(base[i - 1])
                            else:
                                x0 = _num(init.get(o), float("nan"))
                                x = x0 if (math.isfinite(x0) and x0 > 0.0) else float(base[0])
                        x = step(x, float(q[i]), float(h[i]), float(c[i]), p, K)
                        if tmask[i]:
                            y[i] = x
                    else:
                        x = None
                if not np.all(np.isfinite(y)):
                    return dict(out)
                res[o] = y
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['wildlife_gated_qh'] = _make_wildlife_gated_qh()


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


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R3 wildlife predator law (wl_pred_law)
# Predator channel = corridor-transit law + lagged prey-starvation coupling (memo sec. 1.6 / 8.2, W1 DR7), per region:
#   pred_i(t) = a_i + b6_i EMA6(c) + b40_i EMA40(c) + g_i D_i(t),   D_i = EMA40(EMA10(max(0, (X0 - prey_i) / X0)))
# EMA_tau: y_t = e y_{t-1} + (1 - e) x_t, e = exp(-1/tau), y_{-1} = 0 (reference corridor 0, no deficit).
# prey_i is this chain's own final prey forecast (the layer runs last). Fitted by least squares on observed prey,
# E103L t=150..1350 + P1 t=150..350. Rows with 1-based t < t_a keep the incoming start-up forecast, optionally shifted
# by the reset reading (st["y0_shift"]: + k_i (y0_i - ref_i) exp(-t / tau)); weights ramp linearly to the law over
# t_a..t_b. With st["law_on"] false only the reset-reading shift is applied (incoming forecast otherwise kept).
def _wpl_ema(x, tau):
    e = math.exp(-1.0 / float(tau))
    y = np.empty(len(x), dtype=float)
    prev = 0.0
    for i in range(len(x)):
        prev = e * prev + (1.0 - e) * float(x[i])
        y[i] = prev
    return y


def _wl_pred_law(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    lo_c, hi_c = st.get("corridor_bounds", [0.0, 1.0])
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), lo_c, hi_c)
    e6, e40 = _wpl_ema(c, st["tau_c"][0]), _wpl_ema(c, st["tau_c"][1])
    t = np.arange(1, n + 1, dtype=float)
    w = np.clip((t - float(st["t_a"])) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    X0 = float(st["X0"])
    ys = st.get("y0_shift") or {}
    for o, po in st["prey_of"].items():
        if o not in out or po not in out:
            continue
        prey = np.nan_to_num(np.asarray(out[po], dtype=float), nan=X0, posinf=X0, neginf=0.0)
        s = np.clip((X0 - np.maximum(prey, 0.0)) / X0, 0.0, None)
        d = _wpl_ema(_wpl_ema(s, st["tau_s"][0]), st["tau_s"][1])
        b6, b40, g, a = [float(v) for v in st["coef"][o]]
        law = np.clip(a + b6 * e6 + b40 * e40 + g * d, float(st["lo"]), float(st["hi"]))
        y0 = np.asarray(out[o], dtype=float)
        if o in ys.get("k", {}):
            try:
                v = float((initial or {}).get(o, ys["ref"][o]))
            except (TypeError, ValueError):
                v = float(ys["ref"][o])
            if not math.isfinite(v):
                v = float(ys["ref"][o])
            v = min(max(v, float(ys["y0_lo"])), float(ys["y0_hi"]))
            y0 = y0 + float(ys["k"][o]) * (v - float(ys["ref"][o])) * np.exp(-t / float(ys["tau"]))
        res[o] = (1.0 - w) * y0 + w * law if st.get("law_on", True) else y0
    return res


_LAYERS["wl_pred_law"] = _wl_pred_law



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 wildlife predator start-up (wl_pred_su)
# Reset-reading start-up for the predator channel. The reset reading y0 (1-based t = 0) sits far above the predator law
# level (census 8-15 vs ~2.3); the excess decays as a fast and a slow pool, both drained faster by an open corridor
# (emigration) and by hunting:
#   pred_i(t) = law_i(t) + (y0_i - c0) H(t) taper(t),   H(t) = w exp(-S1(t)) + (1 - w) exp(-S2(t)),
#   Sj(t) = sum_{s <= t} (1 / tau_j + kc c(s) + kq q(s) / 8),   taper(t) = clip((t_b - t) / (t_b - t_a), 0, 1).
# law_i = the wl_pred_law law (same coefficients and clip; EMAs from t = 1 on this chain's final prey forecast).
# Rows t >= t_b keep the incoming output; a missing / non-finite reading keeps the incoming output for that observable.
def _wl_pred_su(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    lw = st["law"]
    lo_c, hi_c = lw.get("corridor_bounds", [0.0, 1.0])
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), lo_c, hi_c)
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0)
    e6, e40 = _wpl_ema(c, lw["tau_c"][0]), _wpl_ema(c, lw["tau_c"][1])
    t = np.arange(1, n + 1, dtype=float)
    tap = np.clip((float(st["t_b"]) - t) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    extra = float(st["kc"]) * c + float(st["kq"]) * q / 8.0
    w = float(st["w"])
    H = (w * np.exp(-np.cumsum(1.0 / float(st["tau"][0]) + extra))
         + (1.0 - w) * np.exp(-np.cumsum(1.0 / float(st["tau"][1]) + extra)))
    rows = t < float(st["t_b"])
    X0 = float(lw["X0"])
    for o, po in lw["prey_of"].items():
        if o not in out or po not in out:
            continue
        try:
            v = float((initial or {}).get(o))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(v):
            continue
        v = min(max(v, float(st["y0_lo"])), float(st["y0_hi"]))
        prey = np.nan_to_num(np.asarray(out[po], dtype=float), nan=X0, posinf=X0, neginf=0.0)
        s = np.clip((X0 - np.maximum(prey, 0.0)) / X0, 0.0, None)
        d = _wpl_ema(_wpl_ema(s, lw["tau_s"][0]), lw["tau_s"][1])
        b6, b40, g, a = [float(x) for x in lw["coef"][o]]
        law = np.clip(a + b6 * e6 + b40 * e40 + g * d, float(lw["lo"]), float(lw["hi"]))
        y = np.asarray(out[o], dtype=float)
        res[o] = np.where(rows, law + (v - float(st["c0"])) * H * tap, y)
    return res


_LAYERS["wl_pred_su"] = _wl_pred_su



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R5 wildlife slew predator law (wl_pred_slew)
# wl_pred_law with a slew-limited fast corridor state (open corridor = fast emigration; closing = re-settlement of
# returning animals at a capped rate, so regional predator totals recover near-linearly instead of exponentially):
#   c > z: z += (c - z) / tau_up;   c <= z: z -= min((z - c) / tau_dn, cap);   z(-1) = 0
#   pred_i(t) = a_i + bf_i z(t) + bs_i EMA_ts(c) + g_i EMA_s2(EMA_s1(max(0, (X0 - prey_i) / X0)))
# Rows with 1-based t < t_a keep the incoming forecast; linear ramp to the law over t_a..t_b (as wl_pred_law).
def _wps_slew(c, tu, td, cap):
    z = np.empty(len(c), dtype=float)
    p = 0.0
    for i in range(len(c)):
        v = float(c[i])
        if v > p:
            p = p + (v - p) / tu
        else:
            p = p - min((p - v) / td, cap)
        z[i] = p
    return z


def _wl_pred_slew(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    lo_c, hi_c = st.get("corridor_bounds", [0.0, 1.0])
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), lo_c, hi_c)
    zf = _wps_slew(c, float(st["tau_up"]), float(st["tau_dn"]), float(st["cap"]))
    es = _wpl_ema(c, st["tau_slow"])
    t = np.arange(1, n + 1, dtype=float)
    w = np.clip((t - float(st["t_a"])) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    X0 = float(st["X0"])
    for o, po in st["prey_of"].items():
        if o not in out or po not in out:
            continue
        prey = np.nan_to_num(np.asarray(out[po], dtype=float), nan=X0, posinf=X0, neginf=0.0)
        s = np.clip((X0 - np.maximum(prey, 0.0)) / X0, 0.0, None)
        d = _wpl_ema(_wpl_ema(s, st["tau_s"][0]), st["tau_s"][1])
        bf, bs, g, a = [float(v) for v in st["coef"][o]]
        law = np.clip(a + bf * zf + bs * es + g * d, float(st["lo"]), float(st["hi"]))
        y0 = np.asarray(out[o], dtype=float)
        res[o] = (1.0 - w) * y0 + w * law
    return res


_LAYERS["wl_pred_slew"] = _wl_pred_slew



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 wildlife food-surplus rebound (wl_food_r7)
# Prey post-crash rebound through a regional food surplus S in [0, 1] (brief: food renewal shares a finite resource).
# S fills while this chain's prey forecast x is low and is eaten down once prey return (S(-1) = 0):
#   S += a (1 - S) clip((thx - x) / 10, 0, 1) - b S (x / K)^m,   clipped to [0, 1]
# On reference-like rows (q <= q_max, h >= h_min, c <= c_max) a rebound recursion runs, restarted from the previous
# output row at each entry into such a block:
#   z += r z (1 - (z / (ke (1 + M S)))^theta) - min(q, e z) - dh (1 - h) z - dc c z,   ke = K (1 - kh (1 - h)),  z >= fl
# and the output is y + min(1, S / sw) (z - y) (identity when S = 0). Other rows keep the incoming output.
# Any failure or non-finite value keeps the incoming output for that observable.
def _wfr_ctrl(actions, c, ref, lo, hi):
    return np.clip(_pk_ctrl(actions, c, ref), lo, hi)


def _wl_food_r7(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = _wfr_ctrl(actions, "hunting_quota", 0.0, 0.0, 8.0)
    h = _wfr_ctrl(actions, "habitat_protection", 1.0, 0.0, 1.0)
    c = _wfr_ctrl(actions, "corridor_access", 0.0, 0.0, 1.0)
    for o, pr in st["params"].items():
        if o not in out:
            continue
        try:
            yc = np.asarray(out[o], dtype=float)
            y = yc.copy()
            r_, th, Mx, a, b, thx, sw, mm = [float(pr[k]) for k in ("r", "theta", "M", "a", "b", "thx", "sw", "m")]
            K, kh, e, dh, dc, fl = [float(pr[k]) for k in ("K", "kh", "e", "dh", "dc", "fl")]
            S = 0.0
            z = None
            qr, hr, cr = [float(v) for v in st.get("ref_gate", [0.5, 0.9, 0.1])]
            for i in range(n):
                if q[i] <= qr and h[i] >= hr and c[i] <= cr:
                    if z is None:
                        z = float(y[i - 1]) if i > 0 else float(yc[0])
                    ke = K * (1.0 - kh * (1.0 - h[i]))
                    kf = ke * (1.0 + Mx * S)
                    zr = max(z, 0.0) / kf
                    z = max(fl, z + r_ * z * (1.0 - zr ** th) - min(q[i], e * z) - dh * (1.0 - h[i]) * z - dc * c[i] * z)
                    y[i] = yc[i] + min(1.0, S / sw) * (z - yc[i])
                else:
                    z = None
                xi = float(y[i])
                ramp = min(max((thx - xi) / 10.0, 0.0), 1.0)
                S = S + a * (1.0 - S) * ramp - b * S * (max(xi, 0.0) / K) ** mm
                S = min(max(S, 0.0), 1.0)
            if np.all(np.isfinite(y)):
                res[o] = y
        except Exception:
            res[o] = out[o]
    return res


_LAYERS["wl_food_r7"] = _wl_food_r7



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 wildlife early-hunt prey law (wl_gqh_early_r7)
# The wildlife_gated_qh block re-entry law (same fitted parameters r, theta, e, kh, dh, dc, fl and K) on gated rows with
# 1-based t < t_hi, where wildlife_gated_qh keeps the incumbent. Gate: hunting_quota >= q_min, minus the knife band
# |q - gmax_o| < knife_half when st["gmax"] names the region. Each gated block restarts from the previous output row
# (the reset reading when the block starts at t = 1):
#   x += r x (1 - (x / ke)^theta) - min(q, e x) - dh (1 - h) x - dc c x,   ke = K (1 - kh (1 - h)),   x >= fl
# Rows with t >= t_hi and non-gated rows keep the incoming output. Any failure keeps the incoming output.
def _wge_step(x, q, h, c, p, K):
    ke = K * (1.0 - p["kh"] * (1.0 - h))
    xr = max(x, 0.0) / ke
    g = p["r"] * x * (1.0 - xr ** p["theta"])
    return max(p["fl"], x + g - min(q, p["e"] * x) - p["dh"] * (1.0 - h) * x - p["dc"] * c * x)


def _wl_gqh_early_r7(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0)
    h = np.clip(_pk_ctrl(actions, "habitat_protection", 1.0), 0.0, 1.0)
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), 0.0, 1.0)
    t_hi = int(st.get("t_hi", 100))
    q_min = float(st.get("q_min", 5.0))
    half = float(st.get("knife_half", 0.2))
    gmax = st.get("gmax") or {}
    init = initial if isinstance(initial, dict) else {}
    for o, pr in st["params"].items():
        if o not in out:
            continue
        try:
            p = {k: float(pr[k]) for k in ("r", "theta", "e", "kh", "dh", "dc", "fl")}
            K = float(st["K"][o])
            gm = float(gmax.get(o, -1000.0))
            base = np.asarray(out[o], dtype=float)
            if base.shape != (n,) or not (K > 0.0):
                continue
            y = base.copy()
            x = None
            for i in range(min(n, max(t_hi - 1, 0))):
                if q[i] >= q_min - 1e-12 and not (abs(q[i] - gm) < half):
                    if x is None:
                        if i > 0:
                            x = float(y[i - 1])
                        else:
                            try:
                                x0 = float(init.get(o, float("nan")))
                            except (TypeError, ValueError):
                                x0 = float("nan")
                            x = x0 if (math.isfinite(x0) and x0 > 0.0) else float(base[0])
                    x = _wge_step(x, float(q[i]), float(h[i]), float(c[i]), p, K)
                    y[i] = x
                else:
                    x = None
            if np.all(np.isfinite(y)):
                res[o] = y
        except Exception:
            res[o] = out[o]
    return res


_LAYERS["wl_gqh_early_r7"] = _wl_gqh_early_r7



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R8 wildlife predator hunting response (wl_pred_hunt_r8)
# Predators rise transiently when hunting starts behind a closed corridor (harvest drives prey into exposed pasture) and
# dip after it stops; the effect fades as the corridor opens (animals can leave):
#   pred_i += b (EMA_tf(q / 8) - EMA_ts(q / 8)) (1 - EMA_tc(c)) w(t),   w(t) = clip((t - t_a) / (t_b - t_a), 0, 1)
# EMAs as wl_pred_law (state 0 at the reference action). Output floored at 0. Prey are unchanged.
def _wl_pred_hunt_r8(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0) / 8.0
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), 0.0, 1.0)
    f = (_wpl_ema(q, st["tau_f"]) - _wpl_ema(q, st["tau_s"])) * (1.0 - _wpl_ema(c, st["tau_c"]))
    t = np.arange(1, n + 1, dtype=float)
    w = np.clip((t - float(st["t_a"])) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    for o, b in st["coef"].items():
        if o not in out:
            continue
        y = np.asarray(out[o], dtype=float)
        z = np.maximum(y + float(b) * f * w, 0.0)
        if z.shape == (n,) and np.all(np.isfinite(z)):
            res[o] = z
    return res


_LAYERS["wl_pred_hunt_r8"] = _wl_pred_hunt_r8


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH W1 wildlife prey refuge law (wl_refuge_w1)
# Low-density hunting harvest with a refuge (sheltered browse): harvest per capita q x^(m-1) / (x^m + H^m) falls as prey
# thin out, so the hunted equilibrium depends on (quota, protection, corridor) instead of one fixed floor.
# Mode "pin": rows where the incoming prey sits on the gated law's floor fl (|y - fl| < tol) with q >= q_min.
# Mode "below": additionally, rows of a gated block (q >= q_min, t >= t_min) once the incoming prey is below x_s.
# On such runs of consecutive rows the output follows (z starts at the incoming value of the first row of the run):
#   z += z (r0 - dh (1 - h) - dc c - q z^(m-1) / (z^m + H^m)),   z clipped to [lo, hi]
# Rows with h < h_min (default 0) never qualify. Other rows keep the incoming output. Any failure or non-finite value keeps the incoming output for that observable.
def _wl_refuge_w1(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0)
    h = np.clip(_pk_ctrl(actions, "habitat_protection", 1.0), 0.0, 1.0)
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), 0.0, 1.0)
    q_min = float(st.get("q_min", 5.0))
    mode = str(st.get("mode", "pin"))
    t_min = int(st.get("t_min", 1))
    h_min = float(st.get("h_min", 0.0))
    for o, pr in st["params"].items():
        if o not in out:
            continue
        try:
            r0, dh, dc, H, mm = [float(pr[k]) for k in ("r0", "dh", "dc", "H", "m")]
            fl, tol, lo, hi = [float(pr[k]) for k in ("fl", "tol", "lo", "hi")]
            xs = float(pr.get("x_s", -1.0))
            yc = np.asarray(out[o], dtype=float)
            if yc.shape != (n,):
                continue
            y = yc.copy()
            z = None
            for i in range(n):
                on = q[i] >= q_min - 1e-12 and abs(yc[i] - fl) < tol and h[i] >= h_min - 1e-12
                if not on and mode == "below" and q[i] >= q_min - 1e-12 and i + 1 >= t_min and h[i] >= h_min - 1e-12:
                    on = (z is not None) or (yc[i] < xs)
                if on:
                    if z is None:
                        z = float(yc[i - 1]) if (i > 0 and abs(yc[i] - fl) < tol) else float(yc[i])
                        if abs(yc[i] - fl) >= tol:
                            y[i] = z
                            continue
                    zp = max(z, 1e-6)
                    z = z + z * (r0 - dh * (1.0 - h[i]) - dc * c[i] - q[i] * zp ** (mm - 1.0) / (zp ** mm + H ** mm))
                    z = min(max(z, lo), hi)
                    y[i] = z
                else:
                    z = None
            if np.all(np.isfinite(y)):
                res[o] = y
        except Exception:
            res[o] = out[o]
    return res


_LAYERS["wl_refuge_w1"] = _wl_refuge_w1
