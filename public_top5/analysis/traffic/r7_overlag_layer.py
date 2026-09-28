# ---- traffic_over_lag: PUBLIC_TOP5 R7 loaded-network transit lag into overloaded holds ----
# Source of truth: public_top5/analysis/traffic/r7_overlag_layer.py (appended verbatim to the candidate predict.py).
# A hold whose action is overloaded (ramp > 0 and q/2 > kappa min(s, 1 - s) or q/2 > ov_q2) and that starts on a LOADED
# network (ramp > 0 at the step before; the chain's pulse-from-empty shape only fits empty starts) keeps the vehicles
# already in the network moving: for s < K steps into the hold
#   x(s) = x_K + (x_start - x_K) * h(s),  h(s) = 1 for s < lag, exp(-(s - lag) / tau) after,
# x_start = the chain's output at the step before the hold, x_K = the chain's own output at step K of the hold (or the
# hold's last step when it is shorter). Separate (lag, tau) for flows and speeds. Other steps are unchanged.
def _make_traffic_over_lag():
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
            over = (ramp > RAMP_EPS) & ((q2 > kappa * np.minimum(sig, 1.0 - sig)) | (q2 > float(st["ov_q2"])))
            chg = np.ones(n, bool)
            chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > CONST_TOL, axis=1)
            starts = np.where(chg)[0]
            ends = np.r_[starts[1:], n]
            K = int(st["K"])
            parts = set(st.get("parts", ("flow", "speed")))
            for s0, e in zip(starts, ends):
                s0, e = int(s0), int(e)
                if s0 == 0 or not over[s0] or ramp[s0 - 1] <= RAMP_EPS:
                    continue
                m = min(e - s0, K)
                iK = min(s0 + K, e - 1)
                s = np.arange(m)
                for o in names:
                    kind = "flow" if o.startswith("flow") else "speed"
                    if kind not in parts:
                        continue
                    x0, xK = cur[o][s0 - 1], np.asarray(out[o], float)[iK]
                    h = _h(s, float(st["lag_" + kind]), float(st["tau_" + kind]))
                    cur[o][s0:s0 + m] = xK + (x0 - xK) * h
            for o in ("speed_a", "speed_b"):
                cur[o] = np.clip(cur[o], float(st["v_lo"]), float(st["v_hi"]))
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


_LAYERS['traffic_over_lag'] = _make_traffic_over_lag()
