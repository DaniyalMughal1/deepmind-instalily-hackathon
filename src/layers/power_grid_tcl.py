# Production copy of Shadow structure/r4/power_grid/scout/layer.py (sha256 9d246b284ea1a737), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""power_grid Round 4 structure layer: thermostatic-load (TCL) population submodel that replaces `load`.

Mechanism (kit brief, power_grid): flexible cooling loads with different thermal response times; price shifts their
thermostat settings; each load warms while off, cools while on and switches at separate upper and lower temperature
limits; aggregate consumption depends on the distribution of temperatures and on which loads are already running; a
price pulse synchronises loads and causes a later rebound, and thermal heterogeneity disperses it; every reset starts
from the same asynchronous population at reference price 0.8 (no random hidden phases). The kit PROMPT adds that a
reset randomises only the listed observable initial quantities (so the initial load reading is a randomised state, not
the population).

Real-run signature the incumbent's linear state-space base cannot produce: after a large price rise the load falls onto
a flat floor (all loads off, base load only) and stays there for several steps before a rebound; after a price drop
the load shoots up as synchronised loads switch on together, then rings with a period of ~50-65 steps. The initial-
reading offset between twin runs decays geometrically at ~0.845 per step, independently of the fast TCL response.

Model (normalised temperature x, deadband [s - 1, s + 1], N_LOADS loads, log-normal thermal time constants):
    s_t   = beta (price_t - 0.8)                                    thermostat shift (immediate)
    x_i  <- A + (x_i - A) a_i  (off),  -Em + (x_i + Em) a_i  (on),  a_i = exp(-1 / tau_i),  tau_i = tau_med exp(sig_tau z_i)
    on_i <- on_i ? (x_i > s_t - 1) : (x_i >= s_t + 1)               switch at the lower / upper limit
    F_t   = F_{t-1} + ko (B + P mean(on) - F_{t-1}),  F_{-1} = L_ref = B + P mean(on at reset)
    D_t   = rho D_{t-1},  D_{-1} = L0 - L_ref                         decay of the randomised initial-reading offset
    load_t = F_t + D_t
  Reset population: the asynchronous steady cycle at s = 0 (price 0.8) with deterministic phases (golden-ratio
  sequence); z_i = standard-normal quantiles of (i + 0.5) / N. Only price drives load. L0 = the initial load reading
  clipped to [B, B + P] (non-finite / missing: D = 0).
  load is replaced entirely; frequency and renewable_share are the incumbent chain's output, bit for bit. On any
  failure or non-finite value the incumbent output is returned unchanged.

Fit (training rows only; FC masks are prefixes): 9 parameters (B, P, A, Em, beta, tau_med, sig_tau, ko, rho) in the
fixed box LO/HI, minimising the mean absolute load error over all training rows, by scipy differential_evolution
(seed 0, popsize 15, maxiter 600, tol 1e-8, atol 0, mutation (0.5, 1), recombination 0.7, sobol init, vectorised,
deferred updating, no polish). Deterministic; single process.
"""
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


# ------------------------------------------------------------------ apply side (numpy + math only)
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


def simulate_batch(TH, price, L0, n_loads=N_LOADS):
    """Load paths for parameter sets TH (9, S) and one price sequence (already clipped). L0: float or None (no
    initial offset). Returns (S, T). Every element follows the same arithmetic as a single-parameter run."""
    B, P, A, Em, beta, tau_med, sig_tau, ko, rho = (np.atleast_1d(np.asarray(v, float)) for v in TH)
    E = -Em
    tau, x, on = _population(A, E, tau_med, sig_tau, n_loads)
    a = np.exp(-1.0 / tau)
    c1, c2 = (1.0 - a) * A[:, None], (1.0 - a) * (A - E)[:, None]
    Lref = B + P * (np.count_nonzero(on, axis=1) / n_loads)
    F = Lref.copy()
    D = (np.clip(float(L0), B, B + P) - Lref) if L0 is not None else np.zeros_like(B)
    T = len(price)
    out = np.empty((len(B), T))
    for t in range(T):
        s = (beta * (price[t] - P_REF))[:, None]
        x = x * a + c1 - on * c2
        on = np.where(on, x > s - 1.0, x >= s + 1.0)
        F += ko * (B + P * (np.count_nonzero(on, axis=1) / n_loads) - F)
        D *= rho
        out[:, t] = F + D
    return out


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


# ------------------------------------------------------------------ fit side (scipy allowed)
def _rows(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)[:n]


def fit(sd, train, base_pred=None, n_loads=N_LOADS, seed=DE_SEED, maxiter=DE_MAXITER, popsize=DE_POPSIZE):
    """TCL parameters from the fold's training rows only (masks are prefixes or None). Deterministic."""
    from scipy.optimize import differential_evolution  # noqa: PLC0415
    meta = sd["meta"]
    st = {"kind": KIND, "n_loads": int(n_loads), "bounds": [float(x) for x in meta["bounds"][PRICE]],
          "ref": float(meta["r"][PRICE]), "names": list(NAMES)}
    data = []
    for run, mask in train:
        y = np.asarray(run["y"][LOAD], dtype=float)
        rows = _rows(run, mask)[:len(y)] & np.isfinite(y)
        if not rows.any():
            continue
        last = int(np.nonzero(rows)[0].max()) + 1
        data.append((_price(st, run["actions"][:last]), _L0(run["initial"]), rows[:last], y[:last]))
    nrows = int(sum(r.sum() for _, _, r, _ in data))
    st["n_rows"] = nrows
    if nrows < MIN_ROWS:
        st["active"] = False
        return st

    def loss(X):
        tot = np.zeros(X.shape[1])
        for p, L0, rows, y in data:
            tot += np.abs(simulate_batch(X, p, L0, n_loads)[:, rows] - y[rows][None, :]).sum(axis=1)
        return tot / nrows

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = differential_evolution(loss, list(zip(LO, HI)), seed=seed, popsize=popsize, maxiter=maxiter, tol=1e-8,
                                   atol=0, mutation=(0.5, 1.0), recombination=0.7, polish=False, init="sobol",
                                   vectorized=True, updating="deferred")
    th = [float(v) for v in r.x]
    st.update(active=_valid(th), theta=th, train_mae=float(r.fun), nit=int(r.nit))
    return st
