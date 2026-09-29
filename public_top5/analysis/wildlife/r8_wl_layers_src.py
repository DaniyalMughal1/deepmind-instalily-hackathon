


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 wildlife early-hunt prey law (wl_gqh_early_r7)
# The wildlife_gated_qh block re-entry law (same fitted parameters r, theta, e, kh, dh, dc, fl and K) on gated rows with
# 1-based t < t_hi, where wildlife_gated_qh keeps the incumbent. Gate: hunting_quota >= q_min, minus the knife band
# |q - gmax_o| < knife_half when st["gmax"] names the region. Each gated block restarts from the previous output row
# (the reset reading when the block starts at t = 1):
#   x += r x (1 - (x / ke)^theta) - min(q, e x) - dh (1 - h) x - dc c x,   ke = K (1 - kh (1 - h)),   x >= fl
# Rows with t >= t_hi and non-gated rows keep the incoming output. Any failure keeps the incoming output.
def _wge_step(x, q, h, c, p, K):
    ke = K * (1.0 - p["kh"] * (1.0 - h))
    xr = max(x, 0.0) / ke
    g = p["r"] * x * (1.0 - xr ** p["theta"])
    return max(p["fl"], x + g - min(q, p["e"] * x) - p["dh"] * (1.0 - h) * x - p["dc"] * c * x)


def _wl_gqh_early_r7(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0)
    h = np.clip(_pk_ctrl(actions, "habitat_protection", 1.0), 0.0, 1.0)
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), 0.0, 1.0)
    t_hi = int(st.get("t_hi", 100))
    q_min = float(st.get("q_min", 5.0))
    half = float(st.get("knife_half", 0.2))
    gmax = st.get("gmax") or {}
    init = initial if isinstance(initial, dict) else {}
    for o, pr in st["params"].items():
        if o not in out:
            continue
        try:
            p = {k: float(pr[k]) for k in ("r", "theta", "e", "kh", "dh", "dc", "fl")}
            K = float(st["K"][o])
            gm = float(gmax.get(o, -1000.0))
            base = np.asarray(out[o], dtype=float)
            if base.shape != (n,) or not (K > 0.0):
                continue
            y = base.copy()
            x = None
            for i in range(min(n, max(t_hi - 1, 0))):
                if q[i] >= q_min - 1e-12 and not (abs(q[i] - gm) < half):
                    if x is None:
                        if i > 0:
                            x = float(y[i - 1])
                        else:
                            try:
                                x0 = float(init.get(o, float("nan")))
                            except (TypeError, ValueError):
                                x0 = float("nan")
                            x = x0 if (math.isfinite(x0) and x0 > 0.0) else float(base[0])
                    x = _wge_step(x, float(q[i]), float(h[i]), float(c[i]), p, K)
                    y[i] = x
                else:
                    x = None
            if np.all(np.isfinite(y)):
                res[o] = y
        except Exception:
            res[o] = out[o]
    return res


_LAYERS["wl_gqh_early_r7"] = _wl_gqh_early_r7



# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R8 wildlife predator hunting response (wl_pred_hunt_r8)
# Predators rise transiently when hunting starts behind a closed corridor (harvest drives prey into exposed pasture) and
# dip after it stops; the effect fades as the corridor opens (animals can leave):
#   pred_i += b (EMA_tf(q / 8) - EMA_ts(q / 8)) (1 - EMA_tc(c)) w(t),   w(t) = clip((t - t_a) / (t_b - t_a), 0, 1)
# EMAs as wl_pred_law (state 0 at the reference action). Output floored at 0. Prey are unchanged.
def _wl_pred_hunt_r8(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0) / 8.0
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), 0.0, 1.0)
    f = (_wpl_ema(q, st["tau_f"]) - _wpl_ema(q, st["tau_s"])) * (1.0 - _wpl_ema(c, st["tau_c"]))
    t = np.arange(1, n + 1, dtype=float)
    w = np.clip((t - float(st["t_a"])) / max(float(st["t_b"]) - float(st["t_a"]), 1.0), 0.0, 1.0)
    for o, b in st["coef"].items():
        if o not in out:
            continue
        y = np.asarray(out[o], dtype=float)
        z = np.maximum(y + float(b) * f * w, 0.0)
        if z.shape == (n,) and np.all(np.isfinite(z)):
            res[o] = z
    return res


_LAYERS["wl_pred_hunt_r8"] = _wl_pred_hunt_r8
