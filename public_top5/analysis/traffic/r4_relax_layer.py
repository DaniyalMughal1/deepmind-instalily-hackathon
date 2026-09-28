# ---- traffic_hold_relax: PUBLIC_TOP5 R4 transit-lag relaxation between modelled steady states ----
# Source of truth: public_top5/analysis/traffic/r4_relax_layer.py (appended verbatim to the candidate predict.py).
# A constant-action hold whose action is TR-S1-qualifying (ramp > 0, 3 <= q/2 <= 17.5, q/2 <= 0.9 kappa min(s, 1 - s),
# >= ov_win steps since the last overloaded step) has a modelled steady state: speed a + b q/2 (TR-S1 law) and flow
# q/2 per route (traffic_demand_flow). A ramp == 0 run that starts right after such a step has the empty steady state
# (flow 0, speed v_empty). Between two modelled states the network moves with a transit lag and then relaxes:
#   x(s) = x_end + (x_start - x_end) * h(s),  h(s) = 1 for s < lag, exp(-(s - lag) / tau) after,
# s = steps since the hold (or ramp == 0 run) began, x_start = this layer's own output at the step before (the chain's
# output there), or the empty-network reset state for a hold that starts at step 0 (speed reporting filter from the
# initial reading toward v_empty). Loaded holds are written for s < K only (TR-S1 / demand_flow own s >= K); ramp == 0
# runs are written for their whole length. Parts: "speed_load", "flow_load", "drain" (each optional).
def _make_traffic_hold_relax():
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

    def masks(st, A):
        ctl = list(st.get("controls", CONTROLS))
        ramp, toll, sig = A[:, ctl.index("ramp_metering")], A[:, ctl.index("toll")], A[:, ctl.index("signal_timing")]
        d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
        q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
        g = np.minimum(sig, 1.0 - sig)
        n = len(A)
        over = (ramp > RAMP_EPS) & ((q2 > kappa * g) | (q2 > float(st["ov_q2"])))
        idx = np.where(over, np.arange(n), -10 ** 9)
        so = np.arange(n) - np.maximum.accumulate(idx) if n else np.zeros(0)
        Q = (ramp > RAMP_EPS) & (q2 >= float(st["q2_min"])) & (q2 <= float(st["q2_max"])) \
            & (q2 <= float(st["route_guard_frac"]) * kappa * g) & (so >= int(st["ov_win"]))
        chg = np.ones(n, bool)
        if n > 1:
            chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > CONST_TOL, axis=1)
        return Q, q2, ramp <= RAMP_EPS, chg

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
            names = ("flow_a", "flow_b", "speed_a", "speed_b")
            cur = {}
            for o in names:
                b = np.asarray(out[o], float)
                if b.shape != (n,):
                    return res
                cur[o] = b.copy()
            parts = set(st.get("parts", ("speed_load",)))
            A = _matrix(st, acts)
            Q, q2, empty, chg = masks(st, A)
            K = int(st["K"])
            vlaw = np.clip(float(st["a"]) + float(st["b"]) * q2, float(st["v_lo"]), float(st["v_hi"]))
            vemp = {"speed_a": float(st["v_empty"]["a"]), "speed_b": float(st["v_empty"]["b"])}
            init = initial if isinstance(initial, dict) else {}
            starts = np.where(chg)[0]
            ends = np.r_[starts[1:], n]
            # iterate holds in time order; ramp == 0 runs after a Q step are handled as one drain run
            k = 0
            while k < len(starts):
                s0, e = int(starts[k]), int(ends[k])
                if Q[s0]:
                    m = min(e - s0, K)
                    s = np.arange(m)
                    if "speed_load" in parts:
                        for o in ("speed_a", "speed_b"):
                            if s0 > 0:
                                u = np.full(m, cur[o][s0 - 1])
                                hv = _h(s, float(st["lag_v"]), float(st["tau_v"]))
                            else:
                                v0 = _num(init.get(o), vemp[o])
                                u = vemp[o] + (v0 - vemp[o]) * np.exp(-(s + 1.0) / float(st["tau_r"]))
                                hv = _h(s, float(st["lag_v0"]), float(st["tau_v"]))
                            cur[o][s0:s0 + m] = vlaw[s0] + (u - vlaw[s0]) * hv
                    if "flow_load" in parts:
                        hf = _h(s, float(st["lag_f"]), float(st["tau_f"]))
                        for o in ("flow_a", "flow_b"):
                            f0 = cur[o][s0 - 1] if s0 > 0 else 0.0
                            cur[o][s0:s0 + m] = q2[s0] + (f0 - q2[s0]) * hf
                    k += 1
                    continue
                if "drain" in parts and empty[s0] and s0 > 0 and Q[s0 - 1]:
                    j = k
                    while j + 1 < len(starts) and empty[starts[j + 1]]:
                        j += 1
                    e = int(ends[j])
                    s = np.arange(e - s0)
                    hv = _h(s, float(st["lag_vd"]), float(st["tau_vd"]))
                    hf = _h(s, float(st["lag_fd"]), float(st["tau_fd"]))
                    for o in ("speed_a", "speed_b"):
                        v0 = cur[o][s0 - 1]
                        cur[o][s0:e] = vemp[o] + (v0 - vemp[o]) * hv
                    for o in ("flow_a", "flow_b"):
                        cur[o][s0:e] = cur[o][s0 - 1] * hf
                    k = j + 1
                    continue
                k += 1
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


_LAYERS['traffic_hold_relax'] = _make_traffic_hold_relax()
