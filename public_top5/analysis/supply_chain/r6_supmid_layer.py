"""R6/R7 layer source (exec'd by r6 analysis scripts; r6_build.py appends it verbatim to the candidate predict.py): sc_sup_mid.
Supplier stock under a sustained mid-receiving load (order >= O_MIN, R_LO <= receiving < R_HI), the regime the supplier laws
before it leave to the base (the base holds ~345-350 there). Transport withdraws faster than the line produces, so the stock
runs down linearly at d = clip(K_D * (order - O0), 0, D_MAX) per step to FLOOR, the line then catches up and refills G per step
to TOP, where it holds (one drain-refill cycle per hold; local: E103L t533 (7/step), t998-1062 (7/step to 24, +12/step to
~345, holds), t1090-1174 (6/step to 7, +14/step, holds at 346), late hold-out t1321-1360 (7-8/step, 329 -> 61)).
At a load onset from order 0 the order first withdraws its quantity (S = S_prev - q, held H steps); from another load the law
starts at the chain's value. Leaving the band to order 0 with production effort >= 0.9, the committed goods come back (+RET)
and production refills P_R per step until the cap (then the base again); any other exit hands back to the base at once.
Replaces inventory_supplier on those rows only; every other row and observable unchanged."""


def _make_sc_sup_mid():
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
        o_min, r_lo, r_hi = float(st.get("O_MIN", 35.0)), float(st.get("R_LO", 0.6)), float(st.get("R_HI", 1.2))
        k_d, o0, d_max = float(st.get("K_D", 0.25)), float(st.get("O0", 30.0)), float(st.get("D_MAX", 12.0))
        floor, g, top, h = float(st.get("FLOOR", 20.0)), float(st.get("G", 12.0)), float(st.get("TOP", 345.0)), int(st.get("H", 4))
        ret, p_r = [float(x) for x in st.get("RET", [48.0, 48.0, 30.0])], float(st.get("P_R", 11.6))
        initial = initial if isinstance(initial, dict) else {}
        s_prev = min(max(_nm(initial.get("inventory_supplier"), sup[0] if n else 0.0), 0.0), cap)
        new = sup.copy()
        mode, s, phase, j, k = 0, 0.0, 0, 0, 0              # mode 0 base, 1 mid-load law, 2 post-load refill
        prev_order = 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            prod = min(max(_nm(a.get("production_effort"), 1.0), 0.0), 1.5)
            inband = order >= o_min and r_lo <= recv < r_hi
            if inband:
                if mode != 1:
                    mode, phase, j = 1, 0, 0
                    if prev_order <= 0:
                        s = max(0.0, min(cap, s_prev) - order)
                        j = -h
                    else:
                        s = s_prev
                else:
                    j += 1
                    if j > 0:
                        d = min(max(k_d * (order - o0), 0.0), d_max)
                        if phase == 0:
                            s = max(0.0, s - d)
                            if s <= floor:
                                phase = 1
                        elif phase == 1:
                            s = min(cap, s + g)
                            if s >= top:
                                s, phase = top, 2
            elif mode == 1 and order <= 0 and prod >= 0.9:
                mode, k = 2, 0
                s = min(cap, s + ret[0])
            elif mode == 2 and order <= 0 and prod >= 0.9:
                k += 1
                s = min(cap, s + (ret[k] if k < len(ret) else p_r))
                if s >= cap:
                    mode = 0
            else:
                mode = 0
            prev_order = order
            if mode in (1, 2):
                new[t] = s
            s_prev = new[t]
        res["inventory_supplier"] = np.clip(new, 0.0, cap)
        return res
    return apply


_LAYERS["sc_sup_mid"] = _make_sc_sup_mid()
