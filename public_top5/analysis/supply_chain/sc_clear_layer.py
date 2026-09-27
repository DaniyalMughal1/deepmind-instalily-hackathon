# ---- PUBLIC_TOP5_PUSH supply_chain lane: sc_clear_fixed (fixed transport clearing time for shipments) ----
# After the last order, conveyors empty in a fixed time that does not grow with the load length (local runs: every
# order-0 hold that followed a load, of 15 to 243 steps, had shipments < 1 by +59 at the latest). Shipments = 0 once
# N_ship order-0 steps with receiving >= RECV_MIN have passed since the last order > 0 (until the next order > 0).
def _make_sc_clear_fixed():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "shipments" not in res:
            return res
        n = len(actions)
        n_ship = int(st.get("N_ship", 62))
        rmin = float(st.get("RECV_MIN", 1.0))
        credit = -1
        mask = np.zeros(n, bool)
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0:
                credit = 0
                continue
            if credit < 0:
                continue
            if recv >= rmin:
                credit += 1
            if credit >= n_ship:
                mask[t] = True
        ship = res["shipments"]
        res["shipments"] = np.where(mask, 0.0, np.where(np.isfinite(ship), ship, 0.0))
        return res
    return apply


_LAYERS["sc_clear_fixed"] = _make_sc_clear_fixed()
