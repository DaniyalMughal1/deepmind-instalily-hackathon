# Production copy of Shadow structure/r3/supply_chain/layer.py (sha256 a366d4d8e008e2c7), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""supply_chain structure add-on (Round 3): order-0 "empty system" identity layer on the best-public l2v0.

Mechanism (brief + all 6 real runs): goods move only when ordered ("orders withdraw only available stock"; shipments are
arrivals of dispatched goods); internal buffers and conveyors start empty at reset. The corridor base (l2v0) cannot see
this: order_quantity is 1/6 of its corridor coordinate, so order = 0 with other controls off r looks like a load.
The layer tracks four verified states from the action schedule and the initial reading, and replaces only the
observables whose state is verified; everywhere else the base output passes through unchanged (apart from the cap clip).

  cap        supplier <= cap (cap = mean supplier on training plateau steps; 361.7 +- 1.1 on 3 runs).
  empty      transport empty. True at reset. After a load (order > 0 stretch of length L) it becomes true again once
             max(N0, MULT * L) order-0 steps with receiving >= RECV_MIN have passed (last-stretch rule, Round 1 s04),
             and it stays true while order stays 0. While empty: shipments = 0 (any other controls: no order, no
             dispatch, nothing in transit). Load onset from empty: shipments = 0 for DEAD steps (conveyor dead time).
  retail     after the post-load gate fires: retail = 0 while order stays 0 (and during the DEAD onset steps).
             From reset at order 0 with receiving >= RECV_MIN: retail = max(0, R0 - s (t + 1)) (linear drain, s fitted).
  supplier   from reset at order 0 and production == r: S_t = min(cap, S0 + a_t) for t < 4, then + g per step
             (fitted). After K_S order-0 steps with production >= PROD_MIN: supplier = cap while order stays 0.
             First DEAD steps of a load that starts from a full supplier: supplier = cap - order (flat withdrawal).
Pre-declared constants (from mechanism evidence, not searched on S1): N0 = 80, MULT = 1.5 (Round 1 s04 gate; P1 cleared
in 68 steps after a 60-step load), K_S = 40 (every real refill from 0 reached the cap within 30 steps), DEAD = 3 (all 8
onsets from an empty system: shipments exactly 0 for 3 steps), RECV_MIN = 1.0 and PROD_MIN = 1.0 (every verified drain
and refill ran at receiving 1.5 / production 1.0; interior-hold receiving 0.93 already carried >= 39 units/step).
numpy + math only; never raises on NaN / missing / out-of-bound actions or initials.
"""
import math

import numpy as np

KIND = "supply_chain_order0"
OBS = ("shipments", "inventory_supplier", "inventory_retail")
BASE = "best_public_posthoc"
CONTROLS = ("order_quantity", "lead_time_buy", "product_mix", "production_effort", "receiving_effort", "maintenance")
N0, MULT, K_S, DEAD, RECV_MIN, PROD_MIN = 80, 1.5, 40, 3, 1.0, 1.0
RESET_OFFSETS = 4                          # supplier reset law: per-step offsets for t = 0..3, then a constant slope


# ------------------------------------------------------------------ helpers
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


def _train_rows(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)


def _U(sd, run):
    m = sd["meta"]
    st = {"bounds": {c: list(m["bounds"][c]) for c in CONTROLS}, "ref": {c: m["r"][c] for c in CONTROLS}}
    return _controls(st, run["actions"])


def _is_r(u, ref):
    return np.all(np.abs(u - ref) < 1e-9, axis=1)


# ------------------------------------------------------------------ fit (training rows only, deterministic)
def fit(sd, train):
    m = sd["meta"]
    st = {"kind": KIND, "bounds": {c: list(m["bounds"][c]) for c in CONTROLS}, "ref": {c: m["r"][c] for c in CONTROLS},
          "N0": N0, "MULT": MULT, "K_S": K_S, "DEAD": DEAD, "RECV_MIN": RECV_MIN, "PROD_MIN": PROD_MIN}
    ref = np.array([m["r"][c] for c in CONTROLS])
    plateau, s_drain, offs, slope, y0 = [], [], [[] for _ in range(RESET_OFFSETS)], [], {o: [] for o in OBS}
    for run, mask in train:
        rows = _train_rows(run, mask)
        u = _U(sd, run)
        y = {o: np.asarray(run["y"][o], float) for o in OBS}
        for o in OBS:
            y0[o].append(_num(run["initial"].get(o), np.nan))
        # supplier cap: order-0 zero-run >= 30 and shipments < 0.05 (Round 1 fit_cap)
        zr = 0
        for i in range(len(u)):
            zr = zr + 1 if u[i, 0] == 0 else 0
            if rows[i] and zr >= 30 and y["shipments"][i] < 0.05:
                plateau.append(y["inventory_supplier"][i])
        # reset segment at the reference action r (order 0 since reset)
        k = 0
        while k < len(u) and rows[k] and _is_r(u[k:k + 1], ref)[0]:
            k += 1
        R0, S0 = _num(run["initial"].get("inventory_retail"), np.nan), _num(run["initial"].get("inventory_supplier"), np.nan)
        Rp = R0
        for t in range(k):
            if y["inventory_retail"][t] > 1.0 and Rp > 1.0:
                s_drain.append((Rp - y["inventory_retail"][t]) / 1.0)
            Rp = y["inventory_retail"][t]
        for t in range(min(k, RESET_OFFSETS)):
            if math.isfinite(S0):
                offs[t].append(y["inventory_supplier"][t] - S0)
        for t in range(RESET_OFFSETS, k):
            if y["inventory_supplier"][t] < 300.0:                  # below the cap approach
                slope.append(y["inventory_supplier"][t] - y["inventory_supplier"][t - 1])
    cap_all = max([float(np.max(r["y"]["inventory_supplier"][_train_rows(r, mk)])) for r, mk in train] + [0.0])
    st["cap"] = float(np.mean(plateau)) if len(plateau) >= 10 else cap_all
    st["s_drain"] = float(np.median(s_drain)) if len(s_drain) >= 3 else None
    st["a"] = [float(np.median(v)) for v in offs] if all(len(v) >= 2 for v in offs) else None
    st["g"] = float(np.median(slope)) if len(slope) >= 5 else None
    st["y0_default"] = {o: float(np.nanmedian(v)) if np.isfinite(v).any() else 0.0 for o, v in
                        ((o, np.array(v, float)) for o, v in y0.items())}
    return st


# ------------------------------------------------------------------ state machine (pure function of actions + initial)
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


# ------------------------------------------------------------------ recipe wrapper (Shadow screen)
