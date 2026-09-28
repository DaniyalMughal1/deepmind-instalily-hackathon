"""R4 layer source (exec'd by r4 analysis scripts; r4_b_build.py appends it verbatim to the candidate predict.py): sc_sup_pulse.
Supplier stock under a congested-terminal load (receiving < R_P). The load onset withdraws the order quantity from a (nearly)
full supplier at once and the stock then sits flat while production refills exactly what the congested transport takes
(every local onset from a full supplier at receiving 0.35-0.5: P1 t101, E103L t101/481/504/652/717/937, flat for 11-25
steps at cap - q within +-3). S = cap - q from the onset (order >= O_MIN, supplier output at t-1 >= cap - FULL_TOL), held
while the order stays at q and receiving stays below R_P, for at most J_H steps; the base again afterwards. Every other row
and observable unchanged."""


def _make_sc_sup_pulse():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "inventory_supplier" not in res:
            return res
        sup = np.where(np.isfinite(res["inventory_supplier"]), res["inventory_supplier"], 0.0)
        n = len(actions)
        cap = float(st.get("cap", 361.75))
        o_min, r_p = float(st.get("O_MIN", 35.0)), float(st.get("R_P", 0.6))
        full_tol, j_h = float(st.get("FULL_TOL", 5.0)), int(st.get("J_H", 20))
        initial = initial if isinstance(initial, dict) else {}
        s_prev = min(max(_nm(initial.get("inventory_supplier"), sup[0] if n else 0.0), 0.0), cap)
        new = sup.copy()
        on, j, q0, prev_order = False, 0, 0.0, 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0 and prev_order <= 0:
                on = order >= o_min and recv < r_p and s_prev >= cap - full_tol
                j, q0 = 0, order
            elif on:
                j += 1
                on = order == q0 and recv < r_p and j < j_h
            if on:
                new[t] = max(0.0, cap - q0)
            prev_order = order
            s_prev = new[t]
        res["inventory_supplier"] = np.clip(new, 0.0, cap)
        return res
    return apply


_LAYERS["sc_sup_pulse"] = _make_sc_sup_pulse()
