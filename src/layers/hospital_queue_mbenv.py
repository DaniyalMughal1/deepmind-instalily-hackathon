# Production copy of Shadow structure/r3/hospital_queue/layer.py (sha256 36ae7a8dfefd1e5f), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""hospital_queue structure add-on (Round 3): queue mass-balance ENVELOPE + capacity bound on the best-public l2v1 output.

Mechanism (identities checked on real runs; numbers in screen.json):
  I1  mass balance   Q_t = Q_{t-1} + a0 + e_adm_t - D_t - loss_t. a0 = routine+urgent arrivals (11.49/step whatever the
                     controls); admitted electives e_adm >= 0 can only leave again (the elective stock is never negative).
  I4  bounds         in-service floor <= Q <= referral cap (overflow is referred, not stored).
  capacity (bound)   smoothed discharges D <= C_hi(u) = kappa_hi * m(dg) * max(staffing, s_lo) * (1 + overtime),
                     m(dg) = min(max(dg, dg_lo), 1 - dg): shared staff split between assessment (dg) and treatment
                     (1 - dg). Below the lowest trained staffing / diagnostic allocation no further capacity drop is
                     assumed (capacity is monotone in staff), so the bound stays an upper bound when extrapolating.
  reneging (bound)   routine loss below the referral pin <= rho_hi * (Q - floor) (elective-free drains).
  pin                once the waiting room is full, overflow is referred: settled over-capacity queues sit at or above
                     pin_lo (lowest settled overflow plateau in training, minus a margin).
The routine stock R <= Q therefore obeys R_t >= R_{t-1} + a0_lo - C_hi(u_t) - rho_hi (R_{t-1} - floor) below the pin, so
  Qlo_t = clip(Qlo_{t-1} + a0_lo - C_hi(u_t) - rho_hi * (Qlo_{t-1} - floor), floor, pin_lo),   Qlo_0 = floor
is a lower bound on the true queue for any schedule (electives only add to it). The layer clips
  queue       into [max(floor, Qlo_t), cap]
  discharges  into [0, C_hi(u_t)]
of the base output. A clip toward a set that contains the truth never increases |error|, so the layer only moves the base
where the base breaks a mass-balance or capacity bound. Wait time: unchanged (base output).
Every parameter is fitted by fit() from the training rows only, with pre-declared rules and margins (no search on a fold).
"""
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
# ---- pre-declared constants (mechanism evidence; not tuned on any fold) ----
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


def _since_change(U):
    sc = np.zeros(len(U), int)
    for t in range(1, len(U)):
        sc[t] = 0 if np.any(U[t] != U[t - 1]) else sc[t - 1] + 1
    return sc


def _windows(n, rows, sc, win):
    """Non-overlapping win-step windows [a, b) inside one constant-action segment, all rows in training, a >= 1."""
    out, t = [], 1
    while t < n:
        e = t + 1
        while e < n and sc[e] == sc[e - 1] + 1:
            e += 1
        for a in range(t, e - win + 1, win):
            if rows[a:a + win].all():
                out.append((a, a + win))
        t = e
    return out


def fit(sd, train, const=None):
    """Layer parameters from the training rows only (train = [(run, mask | None)]; masks are prefixes). Deterministic."""
    k = dict(CONST, **(const or {}))
    win = int(k["WIN"])
    runs = []
    for r, m in train:
        U = controls(r["actions"])
        n = len(U)
        rows = np.ones(n, bool) if m is None else np.asarray(m, bool)[:n]
        Q = np.asarray(r["y"]["queue"], float)
        D = np.asarray(r["y"]["discharges"], float)
        runs.append(dict(U=U, Q=Q, D=D, dQ=np.r_[np.nan, np.diff(Q)], rows=rows, sc=_since_change(U), n=n))
    allQ = np.concatenate([x["Q"][x["rows"]] for x in runs])
    # floor / cap: training extremes, used only when witnessed by settled steps at that extreme
    qmin, qmax = float(allQ.min()), float(allQ.max())
    n_floor = int(sum(((x["Q"] < qmin + 1.0) & x["rows"]).sum() for x in runs))
    n_cap = int(sum(((x["Q"] > qmax - 8.0) & x["rows"]).sum() for x in runs))
    floor = qmin if n_floor >= k["FLOOR_WIT"] else None
    cap = qmax if n_cap >= k["FLOOR_WIT"] else None
    fl = floor if floor is not None else 0.0
    # a0_lo: low-queue elective-free steps give a0 exactly (I1, loss ~ 0); otherwise the largest windowed
    # D + dQ on elective-free steps is a lower bound (loss >= 0)
    low, win_in = [], []
    for x in runs:
        N = x["D"] + x["dQ"]
        qprev = np.r_[np.inf, x["Q"][:-1]]
        sel = x["rows"] & (np.arange(x["n"]) >= 1) & (x["U"][:, 1] == 0) & (qprev < 60)
        low.append(N[sel])
        for a, b in _windows(x["n"], x["rows"], x["sc"], win):
            if x["U"][a, 1] == 0:
                win_in.append(float(np.mean(N[a:b])))
    low = np.concatenate(low)
    if len(low) >= 20:
        a0_lo, a0_src = float(np.median(low)), "low_queue_identity"
    else:
        a0_lo, a0_src = (float(max(win_in)) if win_in else 0.0), "max_window_D_plus_dQ"
    # capacity bound: highest saturated productivity D / (m(dg) s (1 + ot)) over win-step windows
    dg_lo = float(min(x["U"][x["rows"], 2].min() for x in runs))
    s_lo = float(min(x["U"][x["rows"], 0].min() for x in runs))
    kap = []
    for x in runs:
        for a, b in _windows(x["n"], x["rows"], x["sc"], win):
            if x["Q"][a - 1:b].min() > k["SAT_Q"]:
                s, dg, ot = x["U"][a, 0], x["U"][a, 2], x["U"][a, 4]
                kap.append(float(np.mean(x["D"][a:b])) / (float(m_of(dg, dg_lo)) * max(s, s_lo) * (1.0 + ot)))
    kappa_hi = k["KAPPA_MARGIN"] * max(kap) if kap else None
    # reneging bound: elective-free windows (no electives in the previous 30 steps), per-capita loss
    rho = []
    for x in runs:
        for a, b in _windows(x["n"], x["rows"], x["sc"], win):
            if x["U"][a, 1] == 0 and x["sc"][a] >= 10 and x["U"][max(a - 30, 0):b, 1].max() == 0:
                q = float(np.mean(x["Q"][a - 1:b - 1]))
                if q > fl + 30:
                    rho.append(float(np.mean(a0_lo - x["D"][a:b] - x["dQ"][a:b])) / (q - fl))
    rho_hi = k["RHO_MARGIN"] * max(rho) if rho else None
    # pin: settled over-capacity plateaus where overflow must be active (net inflow > max routine reneging)
    pins = []
    if rho_hi is not None:
        for x in runs:
            for a, b in _windows(x["n"], x["rows"], x["sc"], win):
                if x["sc"][a] < 10:
                    continue
                q = float(np.mean(x["Q"][a - 1:b - 1]))
                net = a0_lo + x["U"][a, 1] - float(np.mean(x["D"][a:b]))
                if abs(float(np.mean(x["dQ"][a:b]))) < 1.0 and net > rho_hi * (q - fl) + 2.0:
                    pins.append(float(x["Q"][a:b].min()))
    pin_lo = (min(pins) - k["PIN_MARGIN"]) if pins else None
    if pin_lo is not None and cap is not None:
        pin_lo = min(pin_lo, cap)
    return {"kind": KIND, "floor": floor, "cap": cap, "a0_lo": a0_lo, "a0_src": a0_src, "dg_lo": dg_lo, "s_lo": s_lo,
            "kappa_hi": kappa_hi, "rho_hi": rho_hi, "pin_lo": pin_lo,
            "envelope": all(v is not None for v in (kappa_hi, rho_hi, pin_lo)), "dcap": kappa_hi is not None,
            "n_floor": n_floor, "n_cap": n_cap, "n_sat_windows": len(kap), "n_rho_windows": len(rho),
            "n_pin_windows": len(pins), "const": k}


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
