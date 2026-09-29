

# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH W1 wildlife prey refuge law (wl_refuge_w1)
# Low-density hunting harvest with a refuge (sheltered browse): harvest per capita q x^(m-1) / (x^m + H^m) falls as prey
# thin out, so the hunted equilibrium depends on (quota, protection, corridor) instead of one fixed floor.
# Mode "pin": rows where the incoming prey sits on the gated law's floor fl (|y - fl| < tol) with q >= q_min.
# Mode "below": additionally, rows of a gated block (q >= q_min, t >= t_min) once the incoming prey is below x_s.
# On such runs of consecutive rows the output follows (z starts at the incoming value of the first row of the run):
#   z += z (r0 - dh (1 - h) - dc c - q z^(m-1) / (z^m + H^m)),   z clipped to [lo, hi]
# Rows with h < h_min (default 0) never qualify. Other rows keep the incoming output. Any failure or non-finite value keeps the incoming output for that observable.
def _wl_refuge_w1(st, actions, initial, out):
    n = len(actions)
    res = dict(out)
    if n == 0:
        return res
    q = np.clip(_pk_ctrl(actions, "hunting_quota", 0.0), 0.0, 8.0)
    h = np.clip(_pk_ctrl(actions, "habitat_protection", 1.0), 0.0, 1.0)
    c = np.clip(_pk_ctrl(actions, "corridor_access", 0.0), 0.0, 1.0)
    q_min = float(st.get("q_min", 5.0))
    mode = str(st.get("mode", "pin"))
    t_min = int(st.get("t_min", 1))
    h_min = float(st.get("h_min", 0.0))
    for o, pr in st["params"].items():
        if o not in out:
            continue
        try:
            r0, dh, dc, H, mm = [float(pr[k]) for k in ("r0", "dh", "dc", "H", "m")]
            fl, tol, lo, hi = [float(pr[k]) for k in ("fl", "tol", "lo", "hi")]
            xs = float(pr.get("x_s", -1.0))
            yc = np.asarray(out[o], dtype=float)
            if yc.shape != (n,):
                continue
            y = yc.copy()
            z = None
            for i in range(n):
                on = q[i] >= q_min - 1e-12 and abs(yc[i] - fl) < tol and h[i] >= h_min - 1e-12
                if not on and mode == "below" and q[i] >= q_min - 1e-12 and i + 1 >= t_min and h[i] >= h_min - 1e-12:
                    on = (z is not None) or (yc[i] < xs)
                if on:
                    if z is None:
                        z = float(yc[i - 1]) if (i > 0 and abs(yc[i] - fl) < tol) else float(yc[i])
                        if abs(yc[i] - fl) >= tol:
                            y[i] = z
                            continue
                    zp = max(z, 1e-6)
                    z = z + z * (r0 - dh * (1.0 - h[i]) - dc * c[i] - q[i] * zp ** (mm - 1.0) / (zp ** mm + H ** mm))
                    z = min(max(z, lo), hi)
                    y[i] = z
                else:
                    z = None
            if np.all(np.isfinite(y)):
                res[o] = y
        except Exception:
            res[o] = out[o]
    return res


_LAYERS["wl_refuge_w1"] = _wl_refuge_w1
