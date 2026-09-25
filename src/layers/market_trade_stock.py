# Production copy of Shadow structure/r3/market/layer.py (sha256 716555d2a4f279b8), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""Round 3 second-generation structure layer for market: traded volume as a trade-flow stock (on top of st1).

st1 (best public, 0.6289) replaced DEPTH with a verified stock law and left PRICE and VOLUME to the l2v0 corridor filter
bank. For volume, l2v0 has two structural failures:
  (a) it was fitted on the pilot only, where load always coincided with a falling price, so it reads "load" as "extra
      trades": its tau-100/300 filters saturate under any sustained load and its volume settles at ~2.2 whatever the
      composition (E103 interior hold 2.23; category_mimic: > 2.15 on 17-75 % of steps by category);
  (b) it ignores the reset reading (the reset transient is a fixed pilot-shaped decay).
Real data (all 6 runs):
  1. identity: v_t = a v_{t-1} + (1 - a) q_t with v_{-1} = the reset reading, a ~ 0.69 (v_0 / y0 = 0.690-0.705 in all
     runs; memo sys_market section 5);
  2. floor: whenever the price is still, volume settles to ~1.77 whatever the controls (r, midpoint 300-step hold,
     (0.083, 0.037), p; floor_evidence.json: quiet segments 1.77-1.94, the quietest 1.77-1.85; minima 1.759-1.79);
  3. excess trades follow the recent price speed and are smaller under transaction tax: with the TRUE price,
     q = floor + k |dp5| + c |dp5| tax/0.05 fits the volume through the identity at rmse 0.142 (k ~ 1.8, c ~ -0.8,
     floor ~ 1.74), per-run floors 1.63-2.12, interest has no direct effect once price speed is in (a06_trade_mech.py).
Layer (pre-declared from 1-3, nothing searched on the gate fold):
    q_t = floor + k * s_t + c * s_t * tax_t / tax_p,     s_t = min(|p_t - p_{t-5}| / 5, s_max),  p = best-public price
    v_t = a v_{t-1} + (1 - a) q_t,                        v_{-1} = reset reading (clipped), else training median
  floor = 1st percentile of the training volume at t >= 25 (the verified floor: an envelope, not a mean);
  a     = median over training runs of (v_0 - floor) / (y0 - floor)  (first-step identity), clipped to [0.5, 0.9];
  k, c  = linear least squares through the identity on training rows t >= 25, then k >= 0 and k + c >= 0 (excess trades
          are non-negative at every tax level); s_max = largest training price speed (house convention: no extrapolation).
Only "volume" is replaced; price and depth stay exactly the st1 output. The price driver is the best-public model's own
price output, so the layer needs no retraining of the base.
"""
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


# ------------------------------------------------------------------ helpers (numpy + math only)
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


def _meta_block(sd):
    m = sd["meta"]
    return {"bounds": {c: [float(v) for v in m["bounds"][c]] for c in CONTROLS},
            "ref": {c: float(m["r"][c]) for c in CONTROLS}}


def _mask(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)[:n]


# ------------------------------------------------------------------ fit / apply
def fit(sd, train, base_pred=None, win=WIN, floor_q=FLOOR_Q, t0=T0, tax_term=True, floor_mode="envelope"):
    """train = [(run, row_mask or None)]; uses only the training rows. Deterministic.
    base_pred: run -> {obs: array}, the best-public model fitted on the same rows (supplies the price driver); when
    None it is built from recipes.best_known_recipe (same object the gate uses). The keyword arguments other than
    base_pred exist for the sensitivity runs only; the candidate uses the pre-declared defaults."""
    if base_pred is None:
        from recipes import best_known_recipe      # lazy: Production/Shadow src on sys.path
        base_pred = best_known_recipe(sd["system"]).fit(sd, train)
    st = {"kind": KIND, **_meta_block(sd), "tax_p": TAX_P, "win": int(win), "t0": int(t0), "floor_q": float(floor_q),
          "tax_term": bool(tax_term), "floor_mode": floor_mode}
    rows = [(r, _mask(r, m)) for r, m in train]
    late = np.concatenate([np.asarray(r["y"]["volume"], float)[k & (np.arange(len(k)) >= t0)] for r, k in rows])
    floor = float(np.quantile(late, floor_q)) if floor_mode == "envelope" else None
    # identity pole from the first step: v_0 = a y0 + (1 - a) q_0, q_0 ~ floor
    fl = floor if floor is not None else float(np.quantile(late, 0.01))
    ratios = []
    y0s = []
    for r, k in rows:
        y0 = _num(r["initial"].get("volume"), float("nan"))
        if math.isfinite(y0):
            y0s.append(y0)
            if k[0] and y0 - fl > 1.0:
                ratios.append((float(r["y"]["volume"][0]) - fl) / (y0 - fl))
    a = float(np.median(ratios)) if ratios else A_DEFAULT
    a = min(max(a, A_BOUNDS[0]), A_BOUNDS[1])
    # least squares for the excess-trade coefficients through the identity
    X, Y, smax = [], [], 0.0
    for r, k in rows:
        n = len(k)
        s = _speed(base_pred(r)["price"], win)
        smax = max(smax, float(s[k].max()) if k.any() else 0.0)
        tx = _control(st, r["actions"], "transaction_tax") / TAX_P
        cols = [s] + ([s * tx] if tax_term else [])
        if floor is None:
            cols = [np.ones(n)] + cols
        Z = np.column_stack([_stock(c, a, 0.0) for c in cols])
        y0 = _num(r["initial"].get("volume"), float(np.median(y0s)) if y0s else fl)
        decay = a ** np.arange(1, n + 1)
        y = np.asarray(r["y"]["volume"], float) - y0 * decay
        if floor is not None:
            y = y - floor * (1.0 - decay)
        keep = k & (np.arange(n) >= t0)
        X.append(Z[keep])
        Y.append(y[keep])
    X, Y = np.vstack(X), np.concatenate(Y)
    b, *_ = np.linalg.lstsq(X, Y, rcond=None)
    b = [float(v) for v in b]
    if floor is None:
        floor, b = b[0], b[1:]
    k_ = max(b[0], 0.0)
    c_ = max(b[1], -k_) if tax_term else 0.0
    resid = Y - X @ np.array(([] if st["floor_mode"] == "envelope" else [floor]) + [k_] + ([c_] if tax_term else []))
    st.update(a=a, floor=float(floor), k=k_, c=c_, s_max=float(smax) if smax > 0 else 1.0,
              y0_default=float(np.median(y0s)) if y0s else 100.0,
              y0_hi=float(1.5 * max(y0s)) if y0s else 200.0,
              fit_rows=int(len(Y)), resid_rmse=float(math.sqrt(float((resid ** 2).mean()))))
    return st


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
