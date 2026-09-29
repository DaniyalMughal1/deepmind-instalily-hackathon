# ---- traffic_drain_free: PUBLIC_TOP5 R8 free-flow drain after non-overloaded loads that are not TR-S1-qualifying ----
# Source of truth: public_top5/analysis/traffic/r8_drainfree_layer.py (appended verbatim to the candidate predict.py).
# A ramp == 0 run (consecutive closed holds, any other controls) that starts right after a loaded step (ramp > 0) that is
# NOT overloaded (q/2 <= kappa min(s, 1 - s) and q/2 <= ov_q2) empties the network with no persistent front, so both
# routes return to the empty-network speed v_empty (the fresh-reset level) and flows fall to 0:
#   speed_x(s) = v_empty_x + (v_x(start) - v_empty_x) h(s; lag_vd, tau_vd),  flow_x(s) = f_x(start) h(s; lag_fd, tau_fd)
#   h(s) = 1 for s < lag, exp(-(s - lag) / tau) after;  x(start) = the chain's output at the step before the run.
# skip_q = true leaves runs after TR-S1-qualifying steps (3 <= q/2 <= 17.5, q/2 <= 0.9 kappa min(s, 1 - s), >= ov_win
# steps since the last overload) to traffic_hold_relax's 'drain' part (same law), so this layer only adds the other
# non-overloaded triggers: light loads (q/2 < 3), loads within ov_win steps of an overload, the kappa guard band.
# Runs after overloaded steps (pulse drains: slow discharge, lower route-a plateau) are never written.
def _make_traffic_drain_free():
    import math

    import numpy as np

    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    RAMP_EPS = 1e-9
    CONST_TOL = 1e-9
    TOLL_MAX = 5.0

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _matrix(st, actions):
        ctl = st.get("controls", CONTROLS)
        n = len(actions)
        A = np.empty((n, len(ctl)), float)
        for j, c in enumerate(ctl):
            lo, hi = st["bounds"][c]
            ref = min(max(float(st["ref"][c]), lo), hi)
            for i, a in enumerate(actions):
                x = _num(a.get(c) if isinstance(a, dict) else None, ref)
                A[i, j] = lo if x < lo else hi if x > hi else x
        return A

    def _h(s, lag, tau):
        s = np.asarray(s, float)
        return np.where(s < lag, 1.0, np.exp(-np.maximum(s - lag, 0.0) / max(float(tau), 1e-6)))

    def apply(st, actions, initial, out):
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n < 2:
                return res
            names = ("flow_a", "flow_b", "speed_a", "speed_b")
            cur = {}
            for o in names:
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            A = _matrix(st, acts)
            ctl = list(st.get("controls", CONTROLS))
            ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
            d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
            q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
            g = np.minimum(sig, 1.0 - sig)
            loaded = ramp > RAMP_EPS
            over = loaded & ((q2 > kappa * g) | (q2 > float(st["ov_q2"])))
            idx = np.where(over, np.arange(n), -10 ** 9)
            so = np.arange(n) - np.maximum.accumulate(idx)
            Q = loaded & (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"])) \
                & (q2 <= float(st["route_guard_frac"]) * kappa * g) & (so >= int(st["ov_win"]))
            trig = loaded & ~over
            if st.get("skip_q", True):
                trig = trig & ~Q
            trig = trig & (so >= int(st.get("min_so", 0)))
            empty = ~loaded
            vemp = {"speed_a": float(st["v_empty"]["a"]), "speed_b": float(st["v_empty"]["b"])}
            t = 1
            while t < n:
                if empty[t] and not empty[t - 1]:
                    e = t
                    while e < n and empty[e]:
                        e += 1
                    if trig[t - 1]:
                        s = np.arange(e - t)
                        hv = _h(s, float(st["lag_vd"]), float(st["tau_vd"]))
                        hf = _h(s, float(st["lag_fd"]), float(st["tau_fd"]))
                        for o in ("speed_a", "speed_b"):
                            v0 = cur[o][t - 1]
                            cur[o][t:e] = vemp[o] + (v0 - vemp[o]) * hv
                        for o in ("flow_a", "flow_b"):
                            cur[o][t:e] = cur[o][t - 1] * hf
                    t = e
                    continue
                t += 1
            lo_v, hi_v = float(st["v_lo"]), float(st["v_hi"])
            for o in ("speed_a", "speed_b"):
                cur[o] = np.clip(cur[o], lo_v, hi_v)
            for o in ("flow_a", "flow_b"):
                cur[o] = np.maximum(cur[o], 0.0)
            if all(np.all(np.isfinite(cur[o])) for o in names):
                for o in names:
                    if not np.array_equal(cur[o], np.asarray(out[o], float)):
                        res[o] = cur[o]
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_drain_free'] = _make_traffic_drain_free()
