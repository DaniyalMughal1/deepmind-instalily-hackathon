# ---- traffic_recovery_cycle: PUBLIC_TOP5 R4 empty-network pulse response + post-pulse discharge (recovery cycle) ----
# Source of truth: public_top5/analysis/traffic/r4_recov_layer.py (appended verbatim to the candidate predict.py).
# The simulator is deterministic and roads start empty: a pulse-like hold (every control >= box_frac of the way from
# the recovery action r to the pulse action p, ramp > 0) that starts from an empty network (episode start with only
# ramp == 0 steps before it, or >= n_clean r-like (n_clean_other other) closed steps, or a closure that outlasted
# this layer's own modelled drain)
# replays the same congestion build-up, and the closure (r-like action) after it replays the same discharge:
#   pulse, s = 0 .. min(L, s_pulse) - 1 (s = steps since the hold began; T_x held at its last value past 60):
#     speed_x = v_free - k (v_free - T_x(s)) + (v_prev_x - v_free) exp(-(s + 1) / tau_r)   (speed-report filter:
#               v_prev_x = the initial reading at an episode start, else the chain's output at the step before)
#               T_x = full-pulse template (P1 t101-160), k = intensity from the TR-S1 law at q/2,
#               k = (v_free - (a + b q/2)) / (v_free - (a + b q2_full)), clipped to [k_min, 1]
#     flow_a  = 0 for s < lag_a, then phi_a * kappa * signal (starved-route green-share capacity)
#     flow_b  = 0 for s < lag_b, then f_pb
#   drain (closure after a written pulse of length L), s = 0 .. :
#     D_x = d0_x + (dmax_x - d0_x) k^e_x (1 - exp(-L / tau_x))       (discharge length, steps)
#     flow_x = f_d_x for s < D_x, 0 after
#     speed_x: hold (a: decline toward min(v_end, v_free - k (v_free - v_ca)); b: rise toward max(v_end, v_cb)),
#              then a slow ramp over the w_pre_x steps before D_x (fraction f_pre of the gap to the plateau), then
#              plat_x - (1 - f_jump) (plat_x - v_hold) exp(-(s - D_x) / tau_up) from D_x on;
#     written for s < D_x + w_post_x (the base / empty gate owns the rest of the closure).
# carry (optional): a box pulse that starts while this layer's own drain is still discharging a route continues that
# route from the equivalent pulse age s* (first s with k-scaled T_x(s) <= the current speed), with no arrival lag
# (flow_a = phi_a kappa signal, flow_b = f_d_b); its drain uses L + s*.
# Every other step (non-box holds, pulses that start on an unmodelled loaded network, their closures) is unchanged.
def _make_traffic_recovery_cycle():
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

    def _frac(st, A):
        """Per step and control: fraction of the way from the recovery action r to the pulse action p."""
        ctl = list(st.get("controls", CONTROLS))
        U = np.zeros_like(A)
        for j, c in enumerate(ctl):
            r, p = float(st["r"][c]), float(st["p"][c])
            U[:, j] = (A[:, j] - r) / (p - r) if abs(p - r) > 1e-12 else 1.0
        return U

    def _tmpl(T, s):
        T = np.asarray(T, float)
        return T[np.minimum(s, len(T) - 1)]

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
            ctl = list(st.get("controls", CONTROLS))
            A = _matrix(st, acts)
            U = _frac(st, A)
            ramp = A[:, ctl.index("ramp_metering")]
            sg = A[:, ctl.index("signal_timing")]
            toll = A[:, ctl.index("toll")]
            d0, d5, kappa = float(st["D0"]), float(st["D5"]), float(st["kappa"])
            q2 = ramp * (d0 * (d5 / d0) ** (np.clip(toll, 0.0, TOLL_MAX) / TOLL_MAX)) / 2.0
            closed = ramp <= RAMP_EPS
            box = (~closed) & (U.min(axis=1) >= float(st["box_frac"]))
            ramp_j = ctl.index("ramp_metering")
            other = [j for j in range(len(ctl)) if j != ramp_j]
            rlike = closed & (np.abs(U[:, other]).max(axis=1) <= float(st["r_frac"]))
            chg = np.ones(n, bool)
            if n > 1:
                chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > CONST_TOL, axis=1)
            starts = np.where(chg)[0]
            ends = np.r_[starts[1:], n]
            vfree = float(st["v_free"])
            la, lb = float(st["law_a"]), float(st["law_b"])
            vfull = la + lb * float(st["q2_full"])
            init = initial if isinstance(initial, dict) else {}
            T = {"a": st["T_a"], "b": st["T_b"]}
            closed_run = 0          # closed steps immediately before the current segment
            run_rlike = True        # every step of that closed run is r-like
            fresh = True            # every step so far closed (roads start empty)
            drain_d = None          # per-route discharge lengths of the drain written after the last written pulse
            last = None             # the written pulse just before the current closure: dict(L, k, v_end)
            carry_on = bool(st.get("carry", False))
            pad = int(st["clean_pad"])
            for s0, e in zip(starts, ends):
                s0, e = int(s0), int(e)
                L = e - s0
                if box[s0]:
                    # per route: "empty" (template from s = 0) or "carry" (still discharging: continue the template
                    # from the equivalent pulse age); None = the network state is not modelled -> no write
                    n_need = int(st["n_clean"]) if run_rlike else int(st["n_clean_other"])
                    if fresh or (closed_run > 0 and closed_run >= n_need):
                        mode = {"a": "empty", "b": "empty"}
                    elif drain_d is not None:
                        mode = {x: ("empty" if closed_run >= drain_d[x] + pad else "carry") for x in ("a", "b")}
                        if not carry_on and "carry" in mode.values():
                            mode = None
                    else:
                        mode = None
                    last = None
                    if mode is not None:
                        k = (vfree - (la + lb * q2[s0])) / max(vfree - vfull, 1e-6)
                        k = min(max(k, float(st["k_min"])), 1.0)
                        m = min(L, int(st["s_pulse"]))
                        s = np.arange(m)
                        vend, leff = {}, {}
                        for x in ("a", "b"):
                            o = "speed_" + x
                            Tk = vfree - k * (vfree - np.asarray(T[x], float))
                            if s0 > 0:
                                vp = cur[o][s0 - 1]
                            else:
                                vp = _num(init.get(o), vfree)
                            if mode[x] == "empty":
                                sstar = 0
                                off = (vp - vfree) * np.exp(-(s + 1.0) / float(st["tau_r"]))
                            else:
                                below = np.where(Tk <= vp)[0]
                                sstar = int(below[0]) if len(below) else len(Tk) - 1
                                off = np.zeros(m)
                            cur[o][s0:s0 + m] = _tmpl(Tk, s + sstar) + off
                            vend[x] = float(_tmpl(Tk, np.array([min(L + sstar, len(Tk)) - 1]))[0])
                            leff[x] = L + sstar
                        if mode["a"] == "empty":
                            fa = np.where(s < float(st["lag_a"]), 0.0, float(st["phi_a"]) * kappa * sg[s0])
                        else:
                            fa = np.full(m, float(st["phi_a"]) * kappa * sg[s0])
                        if mode["b"] == "empty":
                            fb = np.where(s < float(st["lag_b"]), 0.0, float(st["f_pb"]))
                        else:
                            fb = np.full(m, float(st["f_d_b"]))
                        cur["flow_a"][s0:s0 + m] = fa
                        cur["flow_b"][s0:s0 + m] = fb
                        last = {"L": leff, "k": k, "v_end": vend}
                    drain_d = None
                    closed_run = 0
                    run_rlike = True
                    fresh = False
                    continue
                if closed[s0]:
                    if last is not None and closed_run == 0 and rlike[s0]:
                        k = last["k"]
                        drain_d = {}
                        for x in ("a", "b"):
                            Lp = last["L"][x]
                            d_0, d_m = float(st["d0_" + x]), float(st["dmax_" + x])
                            D = d_0 + (d_m - d_0) * (k ** float(st["e_" + x])) * (1.0 - math.exp(-Lp / float(st["tau_" + x])))
                            D = int(round(D))
                            drain_d[x] = D
                            m = min(L, D + int(st["w_post_" + x]))
                            s = np.arange(m, dtype=float)
                            ve = last["v_end"][x]
                            if x == "a":
                                vtarget = min(ve, vfree - k * (vfree - float(st["v_ca"])))
                            else:
                                vtarget = max(ve, float(st["v_cb"]))
                            vh = ve + (vtarget - ve) * (1.0 - np.exp(-s / float(st["tau_h_" + x])))
                            plat = float(st["plat_" + x])
                            wpre = float(st["w_pre_" + x])
                            pre = np.clip((s - (D - wpre)) / wpre, 0.0, 1.0)
                            v = vh + float(st["f_pre"]) * (plat - vh) * pre
                            post = plat - (1.0 - float(st["f_jump"])) * (plat - vh) * np.exp(-np.maximum(s - D, 0.0) / float(st["tau_up"]))
                            v = np.where(s >= D, post, v)
                            cur["speed_" + x][s0:s0 + m] = v
                            cur["flow_" + x][s0:s0 + m] = np.where(s < D, float(st["f_d_" + x]), 0.0)
                    elif not rlike[s0]:
                        drain_d = None
                    last = None
                    closed_run += L
                    run_rlike = run_rlike and bool(rlike[s0])
                    continue
                # a loaded non-box hold: the network is no longer known to be empty
                last = None
                drain_d = None
                closed_run = 0
                run_rlike = True
                fresh = False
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


_LAYERS['traffic_recovery_cycle'] = _make_traffic_recovery_cycle()
