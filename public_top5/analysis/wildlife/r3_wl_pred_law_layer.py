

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
