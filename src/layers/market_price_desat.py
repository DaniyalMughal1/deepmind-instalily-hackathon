# Production copy of Shadow structure/r6/sat/market/layer.py (sha256 ccf3cb841d0be72a), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer (deploy_fit for the W1 deployment fit)
# and the runtime applies it.
"""market Round 6 (Saturday) candidate: on-corridor sustained price-level de-saturation with a reservation-price floor.

KIND  market_price_desat
OBS   price only (volume and depth are the incumbent chain's output, byte-identical)
BASE  best_public_chain: appended after market_trade_stock, i.e. to the output of boot.best_known_recipe("market") = st2
      ChainRecipe (fixed P1-only l2v0 root + market_depth + market_trade_stock). The incumbent price stays underneath as
      the runtime fallback.

Provenance: the Round-5 lane A layer (structure/r5/market/A/layer.py, sha256 3a06269b...373a; sealed copy in
reserve/wave1/market/candidates/r5A_price_desat_kinked/). Every function body below is byte-identical to that file; the
module is re-ordered into the Production layer format (apply side, then fit side) and gains one fit-side helper,
deploy_fit(), which is the only change: the Wave-1 lambda-0.25 hold (E103L continuation t1151-1280) enters the
DEPLOYMENT s fit. Gate folds (G0) never see W1 rows and use lane A's Round-5 rule unchanged.

Failure it addresses: the incumbent price is the P1-only l2v0 filter bank. Its tau-100/300 filters are clipped at the
charge of P1's single 60-step pulse, so every sustained on-corridor load with lam >= ~0.45 converges to the same ~76.6
whatever the load (4,000-step holds: 76.64 at lam 0.5, 75.5 at 0.78, 76.2 at 1; 84.53 at lam 0.25). Real settled hold
levels: 89.05 at lam 0.25 (W1, late in the run), 82.83 at lam 0.5, 76.44 at lam 0.78 (E103L).
Level law (sealed W1 decision D1 + D5 via R22):
        P_eq(lam) = max(P_p, P_r - s * lam),   s >= P_r - P_p
  P_r, P_p = the incumbent readout's OWN 4,000-step hold levels at r and p (94.983, 76.215).
  s: lane A's pre-declared WLS hold rule: training rows that contain on-corridor interior holds (|u| <= 0.2,
  0.1 <= lam <= 0.9, >= 100 constant steps) identify s by weighted least squares on the holds' settled levels (mean real
  price over each hold's second half, weight = its length), grid [s_lin, 3 s_lin] step 0.001; otherwise
  s = s_lin = P_r - P_p (linear between the endpoints).
Layer (price only):
        u = ir/0.1 - tax/0.05,   lam = clip((ir/0.1 + tax/0.05) / 2, 0, 1),   w = max(0, 1 - |u|)
        G(lam) = P_eq(lam) - P_inc(lam)          (P_inc tabulated on a 101-point lam grid from the incumbent readout)
        D_t = D_{t-1} + (w_t G(lam_t) - D_{t-1}) / tau,   D_{-1} = 0,   tau = 100
        price = clip(incumbent price + D, lo, hi)
  G = 0 at lam = 0 and lam = 1 and w = 0 at |u| = 1, so the layer is exactly zero on every short run, at r, at p and on
  single-control holds. |D| <= max |G| at every step (D is an EMA of w G with 0 <= w <= 1).
"""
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


# ---- apply side (numpy + math only)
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


def p_eq(lam, P_r, P_p, s):
    return np.maximum(P_p, P_r - s * np.asarray(lam, float))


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


# ---- fit side (scipy allowed)
def _meta_block(sd):
    m = sd["meta"]
    return {"bounds": {c: [float(v) for v in m["bounds"][c]] for c in CONTROLS},
            "ref": {c: float(m["r"][c]) for c in CONTROLS}}


def _mask(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)[:n]


def static_curve(base_pred, grid, initial, n=HOLD_N, last=HOLD_LAST):
    """The incumbent readout's own sustained price level at each on-corridor load (deterministic)."""
    out = []
    for g in grid:
        acts = [{"interest_rate": IR_P * float(g), "transaction_tax": TAX_P * float(g)}] * n
        p = np.asarray(base_pred({"tag": "synthetic_hold", "actions": acts, "initial": dict(initial)})["price"], float)
        out.append(float(p[-last:].mean()))
    return np.array(out)


def interior_holds(st, train, u_max=HOLD_U_MAX, lam_rng=HOLD_LAM, min_len=HOLD_MIN, window="half"):
    """Settled levels of on-corridor interior holds inside the training rows: [(lam, level, n_used, tag, t0, t1)]."""
    holds = []
    for r, m in train:
        k = _mask(r, m)
        acts = r["actions"]
        n = len(acts)
        if n == 0:
            continue
        lam, u, _ = _coords(st, acts)
        ir = _control(st, acts, "interest_rate")
        tx = _control(st, acts, "transaction_tax")
        y = np.asarray(r["y"]["price"], float)
        a = 0
        for t in range(1, n + 1):
            brk = t == n or ir[t] != ir[a] or tx[t] != tx[a] or not k[t] or not k[a]
            if brk:
                seg = np.arange(a, t)
                seg = seg[k[seg]]
                if (len(seg) >= min_len and abs(u[a]) <= u_max and lam_rng[0] <= lam[a] <= lam_rng[1]):
                    if window == "half":
                        use = seg[len(seg) // 2:]
                    elif window == "third":
                        use = seg[2 * len(seg) // 3:]
                    else:                                   # "last20"
                        use = seg[-20:]
                    yy = y[use]
                    if np.all(np.isfinite(yy)):
                        holds.append((float(lam[a]), float(yy.mean()), int(len(use)), r.get("tag", "?"), int(seg[0]), int(seg[-1])))
                a = t
    return holds


def fit_slope(holds, P_r, P_p, s_step=S_STEP, s_max_mult=S_MAX_MULT):
    s_lin = P_r - P_p
    if not holds or s_lin <= 0:
        return float(s_lin), "linear_default"
    grid = np.arange(s_lin, s_max_mult * s_lin + s_step / 2, s_step)
    lam = np.array([h[0] for h in holds])
    L = np.array([h[1] for h in holds])
    wt = np.array([h[2] for h in holds], float)
    pred = np.maximum(P_p, P_r - grid[:, None] * lam[None, :])
    cost = ((pred - L[None, :]) ** 2 * wt[None, :]).sum(axis=1)
    return float(grid[int(np.argmin(cost))]), "fitted_on_holds"


def fit(sd, train, base_pred=None, tau=TAU, u_max=HOLD_U_MAX, min_len=HOLD_MIN, window="half", shape="kinked",
        weight="fade", grid_n=GRID_N):
    """train = [(run, row_mask or None)]; training rows only; deterministic. base_pred: the incumbent chain fitted on
    the same rows (the best-public chain, refitted per fold exactly as boot.best_known_recipe). Keyword arguments other
    than base_pred exist for the pre-declared sensitivity runs; the candidate uses the defaults."""
    if base_pred is None:
        from recipes import best_known_recipe      # lazy: Shadow/Production src on sys.path
        base_pred = best_known_recipe(sd["system"]).fit(sd, train)
    st = {"kind": KIND, **_meta_block(sd), "ir_p": IR_P, "tax_p": TAX_P, "tau": float(tau), "shape": shape,
          "weight": weight}
    grid = np.linspace(0.0, 1.0, int(grid_n))
    init = {"price": 100.0, "volume": 100.0, "depth": 100.0}
    Pinc = static_curve(base_pred, grid, init)
    P_r, P_p = float(Pinc[0]), float(Pinc[-1])
    holds = interior_holds(st, train, u_max=u_max, min_len=min_len, window=window)
    if shape == "linear":
        s, how = P_r - P_p, "linear_forced"
    else:
        s, how = fit_slope(holds, P_r, P_p)
    G = p_eq(grid, P_r, P_p, s) - Pinc
    ys = np.concatenate([np.asarray(r["y"]["price"], float)[_mask(r, m)] for r, m in train])
    rng_ = float(ys.max() - ys.min())
    st.update(grid=grid.tolist(), P_inc=Pinc.tolist(), G=G.tolist(), P_r=P_r, P_p=P_p, s=float(s), s_rule=how,
              s_lin=float(P_r - P_p), lam_floor=float((P_r - P_p) / s) if s > 0 else 1.0,
              holds=[list(h) for h in holds], lo=max(0.0, float(ys.min()) - 0.5 * rng_), hi=float(ys.max()) + 0.5 * rng_)
    return st


def deploy_fit(sd, ext, base_pred):
    """Round-6 DEPLOYMENT fit (the only new code; PREREG data scope). ext = the E103L run extended with its Wave-1
    continuation (structure/r6/sat/w1data.extended_long(sd)); base_pred = the frozen best-public chain (layers fitted on
    all of data/runs, identical to the released best-public model). The unchanged fit() runs on the five short runs plus
    the extended long run (all rows), so the W1 lambda-0.25 hold joins the E103L holds in the WLS s fit and the W1 prices
    join the price envelope. Nothing else is refitted."""
    long_tag = sd["long"]["tag"]
    train = [(r, None) for r in sd["runs"] if r["tag"] != long_tag] + [(ext, None)]
    assert len(train) == len(sd["runs"]), "deploy_fit: expected the long run to be replaced by its extension"
    st = fit(sd, train, base_pred=base_pred)
    st["deploy_scope"] = "data/runs short runs + E103L extended with W1 (t1151-1280); base frozen at best-public"
    return st
