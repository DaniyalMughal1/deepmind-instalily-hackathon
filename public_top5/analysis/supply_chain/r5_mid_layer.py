"""R6 layer source (exec'd by r5 analysis scripts; r5_build.py appends it verbatim to the candidate predict.py): sc_sup_midload.
Supplier stock under a sustained load with a part-staffed terminal (order >= O_MIN, R_LO <= receiving < R_HI at the onset and on
every load step). Local E103L: every such load cycles the supplier in a sawtooth (drain to ~10-30, refill, hold near 340,
drain again: t121-420 order 40 recv 0.93; t998-1240 and t1316-1420 order 61 recv 0.81), never the base's steady ~345-350.
The order withdraws its quantity at the onset (S = S_pre - q, every local onset), then the stock drains D per step down to
the cycle's median level L, where it is held for the rest of the load (score-optimal flat level for a sawtooth whose phase is
not identifiable). Leaves the layer (base again) when the load ends, receiving leaves [R_LO, R_HI) or the order drops below
O_MIN. Replaces inventory_supplier on those rows only; every other row and observable unchanged."""


def _make_sc_sup_midload():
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
        o_min, r_lo, r_hi = float(st.get("O_MIN", 35.0)), float(st.get("R_LO", 0.75)), float(st.get("R_HI", 1.2))
        d, lvl, j1 = float(st.get("D", 6.0)), float(st.get("L", 180.0)), int(st.get("J1", 5))
        initial = initial if isinstance(initial, dict) else {}
        s_prev = min(max(_nm(initial.get("inventory_supplier"), sup[0] if n else 0.0), 0.0), cap)
        new = sup.copy()
        on, s, j, prev_order = False, 0.0, 0, 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            ok = order >= o_min and r_lo <= recv < r_hi
            if order > 0 and prev_order <= 0:
                on, j = ok, 0
                s = max(0.0, s_prev - order)
            elif on:
                j += 1
                if not ok:
                    on = False
                elif j >= j1:
                    s = max(min(s, lvl), s - d) if s > lvl else s
            if order <= 0:
                on = False
            prev_order = order
            if on:
                new[t] = s
            s_prev = new[t]
        res["inventory_supplier"] = np.clip(new, 0.0, cap)
        return res
    return apply


_LAYERS["sc_sup_midload"] = _make_sc_sup_midload()
