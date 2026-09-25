# Production copy of Shadow structure/r4/epidemic/A/layer.py (sha256 06d08fcca158ea60), verbatim except that the
# Shadow-only Candidate wrapper and its now-unused `import sys` are removed; src/structure.py fits this layer and the runtime applies it.
"""Round-4 structure layer for epidemic: one-group SEIRS with waning immunity and importation (cases) plus the verified
hospital stock-flow identity with bed cap and waiting list (beds), appended to the best-public chain (l1v0 L1).

Mechanism (sys_epidemic memo sections 1, 4, 5; re-implemented here, parameters fitted per fold on training rows only):
  state fractions S, E, I, R, V (sum 1), per step t with controls (closure cl, mask mk, vaccination vr):
      beta   = b0 (1 - km mk)(1 - kc cl)
      inf    = min(beta S (I + iota), S)                 transmission + importation iota (floor under suppression)
      vac    = min(kv vr S, S - inf)                     vaccination uptake
      onset  = sig E,  rec = gam I,  wan = om R          incubation, recovery, waning immunity (damped oscillation)
      cases[t] = N onset                                 observed daily onsets
      S += -inf - vac + wan;  E += inf - onset;  I += onset - rec;  R += rec - wan + V;  V = vac
  reset state (brief: "unobserved resident compartments start in a fixed age mix determined by the observed initial
  cases"): E0 = c0 / (N sig), I0 = kap E0, S0 fitted, R0 = 1 - S0 - E0 - I0.
  beds: H[t] = (1 - 1/T) H[t-1] + a C[t-1-d] + W   (C = SEIRS cases; C[-1] = initial reading; C[< -1] = q c0),
        H capped at the bed cap, overflow W carried as a waiting list (starts empty, brief).
Replaces daily_cases and hospital_load. The incumbent output is the runtime fallback (any failure or non-finite value
returns `out` unchanged). apply() is numpy + math only.
"""
import math

import numpy as np

KIND = "epidemic_seirs"
OBS = ("daily_cases", "hospital_load")
BASE = "best_public_chain"

C_, H_ = "daily_cases", "hospital_load"
CONTROLS = ("school_closure", "mask_mandate", "vaccination_rate")

# ---------------------------------------------------------------- pre-declared constants (predeclare.json)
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


def _rows(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)[:n]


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


# ---------------------------------------------------------------- simulation (shared by fit and apply)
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


# ---------------------------------------------------------------- fit (training rows only; scipy allowed)
def _names(mech):
    n = list(PNAMES)
    for m in mech:
        n += EXTRA[m]
    return n


def _prep(sd_meta, train, obs=C_):
    st = {"bounds": {c: list(sd_meta["bounds"][c]) for c in CONTROLS}, "ref": {c: sd_meta["r"][c] for c in CONTROLS}}
    data = []
    for r, m in train:
        rows = _rows(r, m)
        if not rows.any():
            continue
        last = int(np.nonzero(rows)[0].max()) + 1
        cl, mk, vr = _controls(st, r["actions"][:last])
        c0 = _num(r["initial"].get(C_), float("nan"))
        y = np.asarray(r["y"][obs], float)[:last]
        data.append((cl, mk, vr, c0, last, y, rows[:last]))
    return st, data


def fit_seirs(data, mech="", loss="log", n_starts=N_STARTS, seed=START_SEED, sigma_c=100.0):
    from scipy.optimize import least_squares
    nm = _names(mech)
    lo = np.array([LO[k] for k in nm], float)
    hi = np.array([HI[k] for k in nm], float)
    if loss == "log":
        targ = [np.log(np.maximum(y, LOG_FLOOR))[rows] for *_, y, rows in data]
    else:
        targ = [(y / sigma_c)[rows] for *_, y, rows in data]

    def resid(x):
        p = dict(zip(nm, x))
        res = []
        for (cl, mk, vr, c0, last, y, rows), tg in zip(data, targ):
            c = np.asarray(seirs_cases(p, cl, mk, vr, c0, last))
            pr = np.log(np.maximum(c, LOG_FLOOR)) if loss == "log" else c / sigma_c
            res.append(pr[rows] - tg)
        r = np.concatenate(res)
        return np.where(np.isfinite(r), r, 1e3)

    rng = np.random.default_rng(seed)
    runs = []
    for s in range(n_starts):
        x0 = lo + (hi - lo) * rng.uniform(0.25, 0.75, len(nm))
        dd = dict(zip(nm, x0))
        dd.update(logsig=math.log(0.3), loggam=math.log(0.2), logb0=math.log(0.5), logN=math.log(3e4), S0=0.6,
                  logom=math.log(0.01) + rng.normal(0, 0.5))
        x0 = np.clip(np.array([dd[k] for k in nm]), lo + 1e-6, hi - 1e-6)
        try:
            f = least_squares(resid, x0, bounds=(lo, hi), max_nfev=NFEV_PER_PARAM * len(nm), x_scale="jac")
            runs.append((float(f.cost), f.x.tolist(), int(f.nfev), int(f.status)))
        except Exception:                                          # a failed start is skipped
            runs.append((float("inf"), None, 0, -99))
    ok = [r for r in runs if r[1] is not None and math.isfinite(r[0])]
    if not ok:
        return None, runs
    best = min(ok, key=lambda r: r[0])
    return dict(zip(nm, best[1])), runs


def fit_identity(train):
    """(a, 1/T, d) by least squares on uncapped training rows; d from D_GRID by RSS on common rows t >= D_T0."""
    best = None
    for d in D_GRID:
        X, Y = [], []
        for r, m in train:
            rows = _rows(r, m)
            c = np.asarray(r["y"][C_], float)
            h = np.asarray(r["y"][H_], float)
            for t in range(D_T0, len(h) - 1):
                if rows[t] and rows[t + 1] and rows[t - d] and h[t] <= CAP_THR and h[t + 1] <= CAP_THR:
                    X.append([c[t - d], -h[t]])
                    Y.append(h[t + 1] - h[t])
        if len(Y) < 20:
            continue
        X, Y = np.array(X), np.array(Y)
        b = np.linalg.lstsq(X, Y, rcond=None)[0]
        rss = float(((X @ b - Y) ** 2).sum())
        if 0.0 < b[0] < 1.0 and 0.01 < b[1] < 0.5 and (best is None or rss < best[0]):
            best = (rss, d, float(b[0]), float(b[1]), len(Y))
    if best is None:
        return dict(DEFAULT_ID, id_fitted=False, n_id_rows=0)
    return {"a": best[2], "invT": best[3], "d": best[1], "id_fitted": True, "n_id_rows": best[4]}


def fit_cap(train):
    hs = np.concatenate([np.asarray(r["y"][H_], float)[_rows(r, m)] for r, m in train])
    hmax = float(hs.max())
    plat = hs[hs >= hmax - PLATEAU_BAND]
    return float(np.median(plat)) if len(plat) >= PLATEAU_MIN else hmax, hmax


def fit_prehistory(train, ident, cap):
    """q in {0, 1}: pre-history case level (x initial reading) that best reproduces the training runs' first
    3(d+1) beds when the identity is driven by the observed cases."""
    d = ident["d"]
    sse = {}
    for q in (0.0, 1.0):
        s = 0.0
        for r, m in train:
            rows = _rows(r, m)
            c = np.asarray(r["y"][C_], float)
            h = np.asarray(r["y"][H_], float)
            k = min(3 * (d + 1), len(h))
            c0 = _num(r["initial"].get(C_), float(c[0]))
            h0 = _num(r["initial"].get(H_), float(h[0]))
            hp = np.asarray(hosp_path(list(c[:k]), h0, c0, ident["a"], ident["invT"], d, cap, q))
            s += float((((hp - h[:k]) ** 2)[rows[:k]]).sum())
        sse[q] = s
    return min(sse, key=lambda q: (sse[q], q)), sse


def fit(sd, train, base_pred=None, mech="", loss="log", n_starts=N_STARTS, seed=START_SEED, d_fixed=None):
    """Layer parameters from the fold's training rows only. JSON-serializable. Deterministic."""
    st, data = _prep(sd["meta"], train)
    data = [(cl, mk, vr, (c0 if math.isfinite(c0) else float(y[0])), last, y, rows)
            for cl, mk, vr, c0, last, y, rows in data]
    p, runs = fit_seirs(data, mech=mech, loss=loss, n_starts=n_starts, seed=seed, sigma_c=sd["sigma"][C_])
    ident = fit_identity(train)
    if d_fixed is not None:
        ident = _identity_fixed_d(train, d_fixed)
    cap, hmax = fit_cap(train)
    q, q_sse = fit_prehistory(train, ident, cap)
    cs = np.concatenate([np.asarray(r["y"][C_], float)[_rows(r, m)] for r, m in train])
    c0s = [_num(r["initial"].get(C_), float("nan")) for r, _ in train]
    h0s = [_num(r["initial"].get(H_), float("nan")) for r, _ in train]
    st.update({"kind": KIND, "ok": p is not None, "mech": mech, "loss": loss,
               "p": {k: float(v) for k, v in (p or {}).items()},
               "a": ident["a"], "invT": ident["invT"], "d": int(ident["d"]), "id_fitted": ident["id_fitted"],
               "n_id_rows": ident["n_id_rows"], "cap": cap, "h_max_train": hmax, "q": q,
               "c_lo": 0.0, "c_hi": float(cs.max() + 0.5 * (cs.max() - cs.min())),
               "c0_ref": float(np.nanmedian(c0s)), "h0_ref": float(np.nanmedian(h0s)),
               "c0_hi": float(cs.max() + 0.5 * (cs.max() - cs.min())),
               "fit_costs": sorted(r[0] for r in runs if math.isfinite(r[0])), "fit_status": [r[3] for r in runs]})
    return st


def _identity_fixed_d(train, d):
    X, Y = [], []
    for r, m in train:
        rows = _rows(r, m)
        c = np.asarray(r["y"][C_], float)
        h = np.asarray(r["y"][H_], float)
        for t in range(D_T0, len(h) - 1):
            if rows[t] and rows[t + 1] and rows[t - d] and h[t] <= CAP_THR and h[t + 1] <= CAP_THR:
                X.append([c[t - d], -h[t]])
                Y.append(h[t + 1] - h[t])
    b = np.linalg.lstsq(np.array(X), np.array(Y), rcond=None)[0]
    return {"a": float(b[0]), "invT": float(b[1]), "d": int(d), "id_fitted": True, "n_id_rows": len(Y)}


# ---------------------------------------------------------------- apply (numpy + math only)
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
