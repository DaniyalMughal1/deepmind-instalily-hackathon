# Production copy of Shadow structure/r4/social_contagion/A/layer.py (sha256 f6f4a4a20a122014), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""social_contagion Round 4 structure layer (lane A): grey-box adoption compartment model per community.

KIND  social_contagion_compartments
OBS   adopters_a, adopters_b  (both replaced by the compartment model; the best-public chain output is the runtime
      fallback whenever the simulation fails or is non-finite)
BASE  best_public_chain: appended to boot.best_known_recipe("social_contagion") (l2v1 per_control), refitted per fold
      exactly as the incumbent.

Mechanisms (brief + sys_social_contagion memo; pre-declared in predeclare.json):
  members M_c; Erlang onboarding pipeline (K = 3 stages, mean delay W: memo D3 dead time 3-5, W 6.5-10);
  interest from local effort seeding*(1-bridge), word of mouth (own and cross community) and, for b, a tie stock built by
  bridge effort seeding*bridge (memo D6/D8, mechanism C); pool depletion f_c (plateaus, memo D5);
  conversion k0 + k1*incentive - kE*E with E = EMA(incentive) (incentive expectations, memo D7, mechanism B);
  promised members (onboarded under incentive, promise = incentive level) churn when the incentive falls below the
  promise (memo D4: "promises accompany waiting cohorts"); churned members enter a refractory pool that holds them out
  of the pool for ~tauR ("disappointed former members need time before reconsidering").
Reset: members = initial reading; promises, queues, refractory, ties, expectation = 0 (brief reset convention).
apply(): numpy + math only. fit(): scipy least_squares, output error on training rows only, six fixed starts.
"""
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


# ------------------------------------------------------------------ simulation (numpy + math only)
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


# ------------------------------------------------------------------ fit (training rows only; scipy allowed here)
def fit(sd, train, base_pred=None, K=K_STAGES, starts=STARTS, pnorm=PROMISE_NORM, breach="abs", weights="train",
        max_nfev=MAX_NFEV):
    from scipy.optimize import least_squares
    data, Ys, y0s = [], [], []
    for r, m in train:
        n = len(r["actions"])
        rows = np.ones(n, bool) if m is None else np.asarray(m, bool)
        if not rows.any():
            continue
        last = int(np.nonzero(rows)[0].max()) + 1
        U = controls(r["actions"])[:last]
        Y = np.column_stack([np.asarray(r["y"][o], float) for o in OBS])[:last]
        y0 = np.array([float(r["initial"][o]) for o in OBS])
        data.append((U, Y, y0, rows[:last]))
        Ys.append(Y[rows[:last]])
        y0s.append(y0)
    Yall = np.vstack(Ys)
    y0s = np.array(y0s)
    if weights == "train":
        s = Yall.std(axis=0)
    else:
        s = np.array([sd["sigma"][o] for o in OBS])
    s = np.where(s > 0, s, 1.0)
    lo = np.array([math.log(LO[k]) for k in NAMES])
    hi = np.array([math.log(HI[k]) for k in NAMES])

    def unpack(x):
        return {k: float(math.exp(v)) for k, v in zip(NAMES, x)}

    def resid(x):
        th = unpack(x)
        rr = []
        for U, Y, y0, rows in data:
            P = simulate(th, U, y0, K=K, pnorm=pnorm, breach=breach)
            rr.append(((P - Y) / s[None, :])[rows].ravel())
        r = np.concatenate(rr)
        return np.where(np.isfinite(r), r, 1e3)

    best = None
    for s0 in starts:
        x0 = np.clip(np.array([math.log({**INIT, **s0}[k]) for k in NAMES]), lo + 1e-9, hi - 1e-9)
        sol = least_squares(resid, x0, bounds=(lo, hi), max_nfev=max_nfev)
        if best is None or sol.cost < best.cost:
            best = sol
    theta = unpack(best.x)
    st = {"kind": KIND, "obs": list(OBS), "theta": theta, "K": int(K), "pnorm": float(pnorm), "breach": breach,
          "cost": float(best.cost), "n_rows": int(len(Yall)), "hi": {}, "y0_bar": {}, "y0_lo": {}, "y0_hi": {}}
    for j, o in enumerate(OBS):
        y = Yall[:, j]
        st["hi"][o] = float(y.max()) + 0.5 * float(y.max() - y.min())
        st["y0_bar"][o] = float(y0s[:, j].mean())
        st["y0_lo"][o] = float(Y0_CLAMP[0] * y0s[:, j].min())
        st["y0_hi"][o] = float(Y0_CLAMP[1] * y0s[:, j].max())
    return st
