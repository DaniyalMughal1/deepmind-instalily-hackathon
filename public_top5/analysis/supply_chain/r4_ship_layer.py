"""R4 layer source (exec'd by r4 analysis scripts; r4_build.py appends it verbatim to the candidate predict.py): sc_ship_level.
Transport throughput floor on shipments under a sustained order. Once an order (>= O_MIN) has run J0 steps, arrivals at the
retailer run at the conveyor throughput: 24-33 per step on every local load with receiving >= 0.45 (E101A/B, E102A/B,
E103L x7) and 17-20 at pulse-like receiving 0.35, while the corridor ridge predicts 2-12 on loads that move only a few
controls. shipments = max(shipments, F) on those rows only, F = F_LO + (F_HI - F_LO) * clip((recv - R_LO) / (R_HI - R_LO), 0, 1),
gated to the locally observed support (receiving >= R_MIN, production effort >= P_MIN). Every other row and observable unchanged."""


def _make_sc_ship_level():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def floor_path(st, actions):
        n = len(actions)
        fl = np.zeros(n)
        f_lo, f_hi = float(st.get("F_LO", 20.0)), float(st.get("F_HI", 25.0))
        r_lo, r_hi = float(st.get("R_LO", 0.35)), float(st.get("R_HI", 0.75))
        j0, o_min = int(st.get("J0", 3)), float(st.get("O_MIN", 35.0))
        r_min, p_min = float(st.get("R_MIN", 0.3)), float(st.get("P_MIN", 0.45))
        cur = 0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            if order <= 0:
                cur = 0
                continue
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            prod = min(max(_nm(a.get("production_effort"), 1.0), 0.0), 1.5)
            if cur >= j0 and order >= o_min and recv >= r_min and prod >= p_min:
                w = min(max((recv - r_lo) / max(r_hi - r_lo, 1e-9), 0.0), 1.0)
                fl[t] = f_lo + w * (f_hi - f_lo)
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


_LAYERS["sc_ship_level"] = _make_sc_ship_level()
