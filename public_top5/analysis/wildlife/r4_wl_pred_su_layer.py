


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 wildlife predator start-up (wl_pred_su)
# Reset-reading start-up for the predator channel. The reset reading y0 (1-based t = 0) sits far above the predator law
# level (census 8-15 vs ~2.3); the excess decays as a fast and a slow pool, both drained faster by an open corridor
# (emigration) and by hunting:
#   pred_i(t) = law_i(t) + (y0_i - c0) H(t) taper(t),   H(t) = w exp(-S1(t)) + (1 - w) exp(-S2(t)),
#   Sj(t) = sum_{s <= t} (1 / tau_j + kc c(s) + kq q(s) / 8),   taper(t) = clip((t_b - t) / (t_b - t_a), 0, 1).
# law_i = the wl_pred_law law (same coefficients and clip; EMAs from t = 1 on this chain's final prey forecast).
# Rows t >= t_b keep the incoming output; a missing / non-finite reading keeps the incoming output for that observable.
def _wl_pred_su(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    lw = st["law"]
    lo_c, hi_c = lw.get("corridor_bounds", [0.0, 1.0])
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), lo_c, hi_c)
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0)
    e6, e40 = _wpl_ema(c, lw["tau_c"][0]), _wpl_ema(c, lw["tau_c"][1])
    t = np.arange(1, n + 1, dtype=float)
    tap = np.clip((float(st["t_b"]) - t) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    extra = float(st["kc"]) * c + float(st["kq"]) * q / 8.0
    w = float(st["w"])
    H = (w * np.exp(-np.cumsum(1.0 / float(st["tau"][0]) + extra))
         + (1.0 - w) * np.exp(-np.cumsum(1.0 / float(st["tau"][1]) + extra)))
    rows = t < float(st["t_b"])
    X0 = float(lw["X0"])
    for o, po in lw["prey_of"].items():
        if o not in out or po not in out:
            continue
        try:
            v = float((initial or {}).get(o))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(v):
            continue
        v = min(max(v, float(st["y0_lo"])), float(st["y0_hi"]))
        prey = np.nan_to_num(np.asarray(out[po], dtype=float), nan=X0, posinf=X0, neginf=0.0)
        s = np.clip((X0 - np.maximum(prey, 0.0)) / X0, 0.0, None)
        d = _wpl_ema(_wpl_ema(s, lw["tau_s"][0]), lw["tau_s"][1])
        b6, b40, g, a = [float(x) for x in lw["coef"][o]]
        law = np.clip(a + b6 * e6 + b40 * e40 + g * d, float(lw["lo"]), float(lw["hi"]))
        y = np.asarray(out[o], dtype=float)
        res[o] = np.where(rows, law + (v - float(st["c0"])) * H * tap, y)
    return res


_LAYERS["wl_pred_su"] = _wl_pred_su
