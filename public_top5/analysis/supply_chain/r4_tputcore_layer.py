"""R4 layer source (exec'd by r4 analysis scripts; r4_b_build.py appends it verbatim to the candidate predict.py): sc_ship_tput_core.
Same transport throughput floor as sc_ship_tput (r4_tput_layer.py), restricted to the congested-terminal corner that every local
pulse covers: the under-load floor applies only while receiving <= R_MAX and production effort >= P_MIN (pulse-like loads:
19.2 at receiving 0.35, 23 at 0.42, 28 at 0.5, 32-37 at 0.7, 5/5 fresh pulses and 3 pulses after other loads), so interior
loads with a staffed terminal or a weak primary line keep the base. F = min(K_R * recv, K_P * prod, F_CAP) from J0 steps after
the onset; after the last order of such a load the conveyors keep delivering for K_POST steps at no less than the last floor."""


def _make_sc_ship_tput_core():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def floor_path(st, actions):
        n = len(actions)
        fl = np.zeros(n)
        k_r, k_p, f_cap = float(st.get("K_R", 55.0)), float(st.get("K_P", 32.0)), float(st.get("F_CAP", 25.0))
        j0, o_min = int(st.get("J0", 4)), float(st.get("O_MIN", 35.0))
        k_post, f_post_max = int(st.get("K_POST", 0)), float(st.get("F_POST_MAX", 1e9))
        r_max, p_min = float(st.get("R_MAX", 0.75)), float(st.get("P_MIN", 1.2))
        cur, last_f, since = 0, 0.0, 10 ** 9
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            if order <= 0:
                if cur > 0:
                    since = 0
                else:
                    since += 1
                cur = 0
                if since < k_post and last_f > 0:
                    recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
                    fl[t] = min(last_f, k_r * recv, f_post_max)
                continue
            since = 10 ** 9
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            prod = min(max(_nm(a.get("production_effort"), 1.0), 0.0), 1.5)
            f = min(k_r * recv, k_p * prod, f_cap) if (order >= o_min and recv <= r_max and prod >= p_min) else 0.0
            if cur >= j0:
                fl[t] = f
                last_f = f
            else:
                last_f = 0.0
            cur += 1
        return fl

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "shipments" not in res:
            return res
        fl = floor_path(st, actions)
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        res["shipments"] = np.where(fl > 0, np.maximum(ship, fl), ship)
        return res
    return apply


_LAYERS["sc_ship_tput_core"] = _make_sc_ship_tput_core()
