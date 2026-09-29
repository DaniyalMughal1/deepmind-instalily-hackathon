"""R8 layer source (exec'd by r7 analysis scripts; r7_build.py appends it verbatim to the candidate predict.py): sc_ship_burst.
Post-load backlog discharge on shipments. Under a low-receiving load (receiving < R_LOAD, order >= O_MIN, L_MIN to L_MAX steps)
the staffed terminal passes only ~55 x receiving per step, so the goods the conveyors bring queue at the terminal. When the
order stops and receiving returns to the staffed level (>= R_POST), the queue discharges: shipments ~29 for 4 steps, ~55 for
6 steps, ~40, then the trailing conveyor contents at ~19 and ~13 until clearing (local, every low-receiving kit pulse ending in
recovery: P1 t160, E103L t671, t951; the model instead decays from ~19). Shipments = max(model, PROFILE[k-1]) on the k-th
order-0 step after such a load while receiving stays >= R_POST (k <= len(PROFILE)); any new order or receiving drop ends it.
Every other row and observable unchanged."""


def _make_sc_ship_burst():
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
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        n = len(actions)
        prof = [float(x) for x in st.get("PROFILE", [])]
        r_load, r_post = float(st.get("R_LOAD", 0.6)), float(st.get("R_POST", 1.2))
        o_min, l_min, l_max = float(st.get("O_MIN", 35.0)), int(st.get("L_MIN", 10)), int(st.get("L_MAX", 10 ** 9))
        fl = np.zeros(n)
        run, low, k = 0, True, -1
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0:
                if run == 0:
                    low = True
                run += 1
                low = low and order >= o_min and recv < r_load
                k = -1
                continue
            if run > 0:
                k = 0 if (low and l_min <= run <= l_max) else -1
                run = 0
            if k < 0:
                continue
            if recv < r_post:
                k = -1
                continue
            if k < len(prof):
                fl[t] = prof[k]
            k += 1
        res["shipments"] = np.where(fl > 0, np.maximum(ship, fl), ship)
        return res
    return apply
