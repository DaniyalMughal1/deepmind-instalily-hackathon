# ---- traffic_route_starve: PUBLIC_TOP5 R4 per-route min(demand, green-share capacity) on route-starved settled holds ----
# Source of truth: public_top5/analysis/traffic/r4_starve_layer.py (appended verbatim to the candidate predict.py).
# On a settled hold (>= K steps since the last action change, ramp > 0) where exactly one route x is over its own
# green-share capacity (q/2 > kappa * share_x, share_a = signal, share_b = 1 - signal) and the other route y is not:
#   flow_x  = cap_frac * kappa * share_x                      (the starved route passes its capacity)
#   flow_y  = q/2                   if q/2 <= q2_other_max    (the other route passes its demand)
#   speed_y = a + b * q/2 (TR-S1)   if q2_min <= q/2 <= q2_max, q/2 <= route_guard_frac * kappa * share_y and
#                                   >= ov_win steps since route y was last over (q/2 > kappa * share_y or q/2 > ov_q2)
# q = ramp * D0 * (D5 / D0) ** (toll / 5) (traffic_demand_flow exp form). speed_x and every other step are unchanged.
def _make_traffic_route_starve():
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

    def _since_true(mask):
        n = len(mask)
        idx = np.where(mask, np.arange(n), -10 ** 9)
        return np.arange(n) - np.maximum.accumulate(idx) if n else np.zeros(0)

    def masks(st, A):
        ctl = list(st.get("controls", CONTROLS))
        ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
        d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
        q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
        n = len(A)
        chg = np.ones(n, bool)
        if n > 1:
            chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > CONST_TOL, axis=1)
        idx = np.where(chg, np.arange(n), 0)
        since = np.arange(n) - np.maximum.accumulate(idx)
        on = (ramp > RAMP_EPS) & (since >= int(st["K"]))
        share = {"a": sig, "b": 1.0 - sig}
        ov = {k: (ramp > RAMP_EPS) & (q2 > kappa * share[k]) for k in "ab"}
        return on, q2, share, ov

    def apply(st, actions, initial, out):
        if not isinstance(out, dict):
            return out
        res = dict(out)
        try:
            if not st.get("enabled", False):
                return res
            acts = list(actions) if actions is not None else []
            n = len(acts)
            if n == 0:
                return res
            cur = {}
            for o in ("flow_a", "flow_b", "speed_a", "speed_b"):
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            A = _matrix(st, acts)
            on, q2, share, ov = masks(st, A)
            kappa = float(st["kappa"])
            parts = set(st.get("parts", ("flow_starved", "flow_other", "speed_other")))
            vlaw = np.clip(float(st["a"]) + float(st["b"]) * q2, float(st["v_lo"]), float(st["v_hi"]))
            for x, y in (("a", "b"), ("b", "a")):
                m = on & ov[x] & ~ov[y]
                if not m.any():
                    continue
                if "flow_starved" in parts:
                    cur["flow_" + x] = np.where(m, float(st["cap_frac"]) * kappa * share[x], cur["flow_" + x])
                if "flow_other" in parts:
                    cur["flow_" + y] = np.where(m & (q2 <= float(st["q2_other_max"])), q2, cur["flow_" + y])
                if "speed_other" in parts:
                    over_y = ov[y] | ((q2 > float(st["ov_q2"])) & (A[:, list(st.get("controls", CONTROLS)).index("ramp_metering")] > RAMP_EPS))
                    my = m & (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"])) \
                        & (q2 <= float(st["route_guard_frac"]) * kappa * share[y]) & (_since_true(over_y) >= int(st["ov_win"]))
                    cur["speed_" + y] = np.where(my, vlaw, cur["speed_" + y])
            if all(np.all(np.isfinite(v)) for v in cur.values()):
                for o, v in cur.items():
                    if not np.array_equal(v, np.asarray(out[o], float)):
                        res[o] = v
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['traffic_route_starve'] = _make_traffic_route_starve()
