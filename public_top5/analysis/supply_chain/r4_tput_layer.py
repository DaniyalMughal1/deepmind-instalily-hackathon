"""R4 layer source (exec'd by r4 analysis scripts; r4_b_build.py appends it verbatim to the candidate predict.py): sc_ship_tput.
Transport throughput floor on shipments while goods are in the pipe. After a load onset (order >= O_MIN) the conveyors deliver
after a 3-4-step dead time, then at the throughput of the binding stage: the staffed terminal (K_R per unit receiving effort,
19.2 at receiving 0.35, 23 at 0.42, 28 at 0.5 on every local pulse), the primary line (K_P per unit production effort; 12-19 at
production 0.5 once the supplier is empty, E102A/B) or forward transport (F_CAP; 24-34 on every local load with receiving >= 0.75).
From J0 steps after the onset: shipments = max(shipments, F), F = min(K_R * recv, K_P * prod, F_CAP). After the last order the
goods already on the conveyors keep arriving for K_POST steps at no less than the last load floor (every local stop: >= 20 for
3 steps, then the backlog burst). Every other row and observable unchanged; K_POST 0 = under-load floor only."""


def _make_sc_ship_tput():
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
            f = min(k_r * recv, k_p * prod, f_cap) if order >= o_min else 0.0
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


_LAYERS["sc_ship_tput"] = _make_sc_ship_tput()
