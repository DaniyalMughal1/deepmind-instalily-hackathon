# ---- traffic_over_drain: PUBLIC_TOP5 R8/R9 per-route free-flow recovery in ramp == 0 runs after OVERLOADED loads ----
# Source of truth: public_top5/analysis/traffic/r9_overdrain_layer.py (appended verbatim to the candidate predict.py).
# traffic_hold_relax ('drain') and traffic_drain_free only write ramp == 0 runs that follow a NON-overloaded load.  After an
# overloaded load (q/2 > kappa min(s, 1 - s) or q/2 > ov_q2) the network discharges a queue first.  Local truth (P1 t161,
# E103L t524 / t589, E101A t26): the route that was NOT over its own green-share capacity at the last loaded step
# (q/2 <= kappa share_x) empties after ~20-24 reference-share drain steps (flow exactly 0 from there) and its speed then
# rises with the speed-report filter (tau ~3.5) to the empty-network level v_empty (48.8-49.0 in 4/4 events), while the
# over-capacity route keeps discharging for 25-36+ steps and settles at a history-dependent plateau (42.2 / 46.4).
# Drain clock per route: c_x(s) = sum_{j <= s} min(1, share_x / 0.5) over the run (share at drain time, the gate's credit).
# Part 'fast' (route not over capacity at the last loaded step), from the first step with c_x >= c_on:
#     speed_x = v_empty_x + (x0 - v_empty_x) exp(-(c_x - c_on + 1) / tau),   x0 = chain speed at the step before;
#     flow_x = 0 once c_x >= c_flow.
# Part 'slow' (route over capacity), optional: flow_x = 0 once c_x >= c_flow_s; speed_x -> plateau p_s once c_x >= c_on_s.
def _make_traffic_over_drain():
    import math

    import numpy as np

    CONTROLS = ("signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort")
    RAMP_EPS = 1e-9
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
            parts = set(st.get("parts", ("fast",)))
            A = _matrix(st, acts)
            ctl = list(st.get("controls", CONTROLS))
            ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
            d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
            q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
            g = np.minimum(sig, 1.0 - sig)
            loaded = ramp > RAMP_EPS
            over = loaded & ((q2 > kappa * g) | (q2 > float(st["ov_q2"])))
            share = {"a": sig, "b": 1.0 - sig}
            g_ref = float(st.get("g_ref", 0.5))
            vemp = {"a": float(st["v_empty"]["a"]), "b": float(st["v_empty"]["b"])}
            c_on, c_fl, tau = float(st["c_on"]), float(st["c_flow"]), max(float(st["tau"]), 1e-6)
            c_on_s, c_fl_s = float(st.get("c_on_s", 1e9)), float(st.get("c_flow_s", 1e9))
            p_s = st.get("p_s")
            empty = ~loaded
            t = 1
            while t < n:
                if empty[t] and not empty[t - 1]:
                    e = t
                    while e < n and empty[e]:
                        e += 1
                    if over[t - 1]:
                        for k in ("a", "b"):
                            fo, so = "flow_" + k, "speed_" + k
                            clk = np.cumsum(np.minimum(1.0, np.maximum(share[k][t:e], 0.0) / g_ref))
                            fast = q2[t - 1] <= kappa * share[k][t - 1]
                            if fast and "fast" in parts:
                                on = np.where(clk >= c_on)[0]
                                if len(on):
                                    i0 = t + int(on[0])
                                    x0 = cur[so][i0 - 1]
                                    cc = clk[i0 - t:]
                                    cur[so][i0:e] = vemp[k] + (x0 - vemp[k]) * np.exp(-(cc - c_on + 1.0) / tau)
                                fz = np.where(clk >= c_fl)[0]
                                if len(fz):
                                    cur[fo][t + int(fz[0]):e] = 0.0
                            if (not fast) and "slow" in parts:
                                fz = np.where(clk >= c_fl_s)[0]
                                if len(fz):
                                    cur[fo][t + int(fz[0]):e] = 0.0
                                if p_s is not None:
                                    on = np.where(clk >= c_on_s)[0]
                                    if len(on):
                                        i0 = t + int(on[0])
                                        x0 = cur[so][i0 - 1]
                                        cc = clk[i0 - t:]
                                        cur[so][i0:e] = float(p_s) + (x0 - float(p_s)) * np.exp(-(cc - c_on_s + 1.0) / tau)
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


_LAYERS['traffic_over_drain'] = _make_traffic_over_drain()
