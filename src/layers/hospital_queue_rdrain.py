# Production copy of Shadow structure/r5/hospital_queue/A/layer.py (sha256 e4f208957475ea26), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""hospital_queue Round 5 structure layer (lane A): r-regime post-overload DRAIN stock-flow submodel for the queue.

KIND  hospital_queue_rdrain
OBS   queue only (wait_time and discharges stay the best-public chain's output, byte-identical)
BASE  best_public_chain: appended after boot.best_known_recipe("hospital_queue") = l2v1 per_control root +
      hospital_queue_mbenv, refitted per fold exactly as the incumbent. The chain output is the runtime fallback.

Mechanism (pre-declared in predeclare.json; evidence in screen.json):
  At the reference recovery action r (staffing 20, elective 0, dg 0.4, urgent 0.6, overtime 0; follow-up ignored: its
  effect on real drains is null, E102A vs E102B) capacity exceeds the verified routine arrivals a0 = 11.49/step, so after
  an overload the queue drains by mass balance (identity I1):
      Dcap_k = Dinf - (Dinf - D0) exp(-k / tauD)          capacity recovery after overload (orientation, fatigue,
                                                          case-mix flushing), k = steps since the switch to r
      D_k    = min(Dcap_k, a0 + (q - floor)+)             work available
      q     <- clip(q + a0 - D_k - rho (q - floor)+, floor, cap)          reneging per capita rho; referral cap
      queue  = max(q, Qlo)                                mbenv's verified lower envelope
  Equilibrium constraint Dinf >= a0: the only fixed point at r is the verified r equilibrium (queue at the in-service
  floor ~23, discharges = a0). Engagement is regime-restricted: a segment of r steps is replaced only if the chain queue
  entering it exceeds Q_ENGAGE AND the action just before it was over capacity by mass balance (a0 + elective > C_hi,
  mbenv's verified capacity UPPER bound), i.e. the law acts only where it was identified (drains after an overload).
  floor, cap, a0, C_hi and the envelope come from hospital_queue_mbenv.fit on the same training rows (the chain's own
  verified parameters); (Dinf, D0, tauD, rho) are fitted on the training rows' real drains only.
apply(): numpy + math only, never raises, returns the base output on any failure. fit(): scipy least_squares, 3 fixed
starts, deterministic.
"""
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
# ---- pre-declared constants (predeclare.json) ----
CONST = dict(R_TOL=1e-6, Q_ENGAGE=150.0, D_WEIGHT=0.3, DINF_LB="a0", OVERLOAD=True, LOSS="lin", SCALE="train",
             STARTS=((12.0, 5.0, 20.0, 0.012), (14.0, 7.0, 40.0, 0.010), (11.6, 8.0, 10.0, 0.014)))
UB = (20.0, 12.0, 200.0, 0.05)
LB_REST = (0.0, 1.0, 0.0)                # D0, tauD, rho lower bounds (Dinf lower bound from DINF_LB)
UB_QUAD_RHO = 5e-4                       # sensitivity only (quadratic reneging)


# ------------------------------------------------------------------ apply side (numpy + math only)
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


# ------------------------------------------------------------------ fit side (training rows only; scipy allowed)
def _train_drains(train, st):
    drains = []
    for r, m in train:
        U = controls(r["actions"])
        n = len(U)
        rows = np.ones(n, bool) if m is None else np.asarray(m, bool)[:n]
        Q = np.asarray(r["y"]["queue"], float)
        D = np.asarray(r["y"]["discharges"], float)
        for a, e in segments(U, lambda t: float(Q[t]) if rows[t] else None, st):
            b = a
            while b < e and rows[b]:
                b += 1
            if b > a:
                drains.append(dict(tag=r["tag"], a=a, e=b, q0=float(Q[a - 1]), Q=Q[a:b], D=D[a:b]))
    return drains


def fit(sd, train, base_pred=None, const=None):
    """Layer parameters from the training rows only (train = [(run, mask | None)], masks are prefixes). Deterministic."""
    from scipy.optimize import least_squares
    from layers import hospital_queue_mbenv as mbl      # src/layers (Production and Shadow: src is on sys.path)
    k = dict(CONST, **(const or {}))
    mp = mbl.fit(sd, train)
    mb = {key: mp[key] for key in ("floor", "cap", "a0_lo", "dg_lo", "s_lo", "kappa_hi", "rho_hi", "pin_lo", "envelope")}
    st = {"kind": KIND, "active": False, "mb": mb, "r_tol": float(k["R_TOL"]), "q_engage": float(k["Q_ENGAGE"]),
          "overload": bool(k["OVERLOAD"]), "loss": k["LOSS"],
          "const": {kk: (list(map(list, v)) if kk == "STARTS" else v) for kk, v in k.items()}}
    ok = (mp["floor"] is not None and mp["cap"] is not None and mp["a0_src"] == "low_queue_identity"
          and mp["kappa_hi"] is not None)
    st.update(floor=mp["floor"], cap=mp["cap"], a0=mp["a0_lo"])
    if not ok:
        st["reason"] = "mbenv floor/cap/a0/capacity not identified on these training rows"
        return st
    drains = _train_drains(train, st)
    st["n_drains"] = len(drains)
    st["drains"] = [[d["tag"], d["a"], d["e"]] for d in drains]
    if not drains:
        st["reason"] = "no training drain"
        return st
    rows_all = []
    for r, m in train:
        n = len(r["actions"])
        rows = np.ones(n, bool) if m is None else np.asarray(m, bool)[:n]
        rows_all.append((np.asarray(r["y"]["queue"], float)[rows], np.asarray(r["y"]["discharges"], float)[rows]))
    if k["SCALE"] == "sigma":
        sQ, sD = sd["sigma"]["queue"], sd["sigma"]["discharges"]
    else:
        sQ = float(np.std(np.concatenate([x[0] for x in rows_all])))
        sD = float(np.std(np.concatenate([x[1] for x in rows_all])))
    fl, cap, a0, wD, loss = st["floor"], st["cap"], st["a0"], float(k["D_WEIGHT"]), k["LOSS"]
    lb_inf = {"a0": a0, "a0+0.5": a0 + 0.5, "free": 6.0}[k["DINF_LB"]]
    lb = [lb_inf, *LB_REST]
    ub = list(UB)
    if loss == "quad":
        ub[3] = UB_QUAD_RHO

    def resid(p):
        rr = []
        for d in drains:
            Qp, Dp = law(p, d["q0"], len(d["Q"]), fl, cap, a0, loss)
            rr.append((Qp - d["Q"]) / sQ)
            if wD > 0:
                rr.append(wD * (Dp - d["D"]) / sD)
        return np.concatenate(rr)

    best, runs = None, []
    for s0 in k["STARTS"]:
        x0 = [max(float(s0[0]), lb_inf + 1e-3), float(s0[1]), float(s0[2]),
              float(s0[3]) if loss == "lin" else float(s0[3]) / 300.0]
        x0 = [min(max(v, lo_ + 1e-9), hi_ - 1e-9) for v, lo_, hi_ in zip(x0, lb, ub)]
        s = least_squares(resid, x0, bounds=(lb, ub), method="trf")
        runs.append({"start": list(map(float, s0)), "x": [float(v) for v in s.x], "cost": float(s.cost)})
        if best is None or s.cost < best.cost:
            best = s
    st.update(Dinf=float(best.x[0]), D0=float(best.x[1]), tauD=float(best.x[2]), rho=float(best.x[3]),
              cost=float(best.cost), starts=runs, sQ=sQ, sD=sD, active=True)
    return st
