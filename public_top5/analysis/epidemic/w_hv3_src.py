


# ---- W epidemic lane: hv3 = hv2s0 (S0 keyed to c0) with a generalized control surface in the transmission rate:
#      beta = b0 (1 - km m^xm)(1 - kc c^xc)(1 + kx c^xc m^xm); xm = xc = 1, kx = 0 reproduces hv2s0 exactly;
#      optional first-order lags tc / tm (steps) on the school / mask effect (1 = immediate = hv2s0) ----
def _make_epidemic_seirs_hv3():
    import math

    import numpy as np

    KIND = "epidemic_seirs_hv3"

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
        xc = p.get("xc", 1.0); xm = p.get("xm", 1.0); kx = p.get("kx", 0.0)
        ac = 1.0 / max(p.get("tc", 1.0), 1.0); am = 1.0 / max(p.get("tm", 1.0), 1.0); ce = 0.0; me = 0.0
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
            ce = c if ac >= 1.0 else ce + ac * (c - ce)
            me = m if am >= 1.0 else me + am * (m - me)
            cg = ce ** xc if ce > 0.0 else 0.0
            mg = me ** xm if me > 0.0 else 0.0
            beta = b0 * (1.0 - km * mg) * (1.0 - kc * cg) * (1.0 + kx * cg * mg)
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

    def hosp_path(C, h0, c0, a, invT, d, cap, q, ab=0.0, de=None, K=0.0):
        """Beds from cases through the identity with cap and waiting list. C[-1] = c0, C[< -1] = q c0 (pre-history).
        hv2: waiting referrals leave the list at rate ab per step; the admission lag may be fractional (linear
        interpolation of neighbouring lags) and may ramp linearly from de at reset to d over the first K steps."""
        n = len(C)
        rho = 1.0 - invT
        H = h0
        W = 0.0
        out = [0.0] * n
        pre = q * c0
        keep = 1.0 - ab
        for t in range(n):
            lag = d if (de is None or K <= 0 or t >= K) else de + (d - de) * (t / K)
            k0 = int(math.floor(lag))
            f = lag - k0
            j = t - 1 - k0
            cj = C[j] if j >= 0 else (c0 if j == -1 else pre)
            if f > 0.0:
                j2 = j - 1
                cj2 = C[j2] if j2 >= 0 else (c0 if j2 == -1 else pre)
                cj = (1.0 - f) * cj + f * cj2
            hn = rho * H + a * cj + W
            if hn > cap:
                W = (hn - cap) * keep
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
            p = dict(st["p"])
            s0 = p["S0"] + float(st.get("s0_slope", 0.0)) * (c0 - float(st.get("s0_cref", 175.0))) / 100.0
            p["S0"] = min(max(s0, 0.05), 1.0)
            C = seirs_cases(p, cl, mk, vr, c0, n)
            C = np.clip(np.asarray(C, float), st["c_lo"], st["c_hi"])
            de = st.get("lag_early")
            H = np.asarray(hosp_path(C.tolist(), h0, c0, float(st["a"]), float(st["invT"]), float(st["d"]),
                                     float(st["cap"]), float(st["q"]), float(st.get("wl_ab", 0.0)),
                                     None if de is None else float(de), float(st.get("lag_ramp", 0.0))), float)
            H = np.clip(H, 0.0, float(st["cap"]))
            if C.shape == (n,) and H.shape == (n,) and np.all(np.isfinite(C)) and np.all(np.isfinite(H)):
                new[C_], new[H_] = C, H
        except Exception:
            return dict(out)
        return new
    return apply


_LAYERS['epidemic_seirs_hv3'] = _make_epidemic_seirs_hv3()
