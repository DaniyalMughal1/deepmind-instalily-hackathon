"""R4 layer source (exec'd by r4 analysis scripts; r4_build.py appends it verbatim to the candidate predict.py): sc_sup_hirecv.
Supplier stock at and after a load onset (order >= O_MIN): the order withdraws its quantity at the onset step, then transport
throughput, set by receiving effort, governs further withdrawal.
(1) Staffed terminal (receiving >= R_SUP at onset): S = min(cap, S_pre + P0) - q (from a full supplier it holds there H_FULL
steps), then transport draws the stock down D per step until empty (production effort < P_HI) or production outruns transport
and it refills G per step (production effort >= P_HI, after J_G steps). The law stops (base again) after J_MAX load steps, or
when receiving drops below R_SUP or the order below O_MIN mid-load. After the last order the committed goods come back (+RET,
per-step returns, when the last production effort >= 0.9) and production refills P_R per step (production effort >= 0.9, else
base) until the cap, where the layer hands back to the base. Local support: E101A/B, E102A/B, E103L t757-801 (5/5 onsets).
(2) Unstaffed terminal (receiving < R_P at onset) from a full supplier: S = cap - q, held while the order and receiving stay
put, for at most J_H steps (base again afterwards). Local support: P1 t101, E103L t101/481/504/652/717/937 (7/7 onsets).
Replaces inventory_supplier on those rows only; every other row and observable unchanged."""


def _make_sc_sup_hirecv():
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
        r_sup, o_min, p_hi = float(st.get("R_SUP", 1.2)), float(st.get("O_MIN", 35.0)), float(st.get("P_HI", 1.2))
        p0, d, g, j_g = float(st.get("P0", 12.0)), float(st.get("D", 30.0)), float(st.get("G", 6.0)), int(st.get("J_G", 3))
        ret, p_r = [float(x) for x in st.get("RET", [48.0, 48.0, 30.0])], float(st.get("P_R", 11.6))
        h_full, full_tol = int(st.get("H_FULL", 0)), float(st.get("FULL_TOL", 5.0))
        j_max = int(st.get("J_MAX", 10 ** 9))
        r_p, j_h = float(st.get("R_P", 0.0)), int(st.get("J_H", 0))    # low-receiving hold (mode 3); R_P 0 = off
        h_mid, d_mid, j_mid = int(st.get("H_MID", 3)), float(st.get("D_MID", 0.0)), int(st.get("J_MID", 0))
        initial = initial if isinstance(initial, dict) else {}
        s_prev = min(max(_nm(initial.get("inventory_supplier"), sup[0] if n else 0.0), 0.0), cap)
        new = sup.copy()
        mode, s, j, k, last_prod = 0, 0.0, 0, 0, 1.0          # mode 0 = base, 1 = under load, 2 = post-load refill
        hold = 0
        prev_order = 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            prod = min(max(_nm(a.get("production_effort"), 1.0), 0.0), 1.5)
            if order > 0:
                if prev_order <= 0:                           # load onset
                    if recv >= r_sup and order >= o_min:
                        mode, j = 1, 0
                        hold = h_full if s_prev >= cap - full_tol else 0
                        s = max(0.0, min(cap, s_prev + p0) - order)
                    elif recv < r_p and order >= o_min and s_prev >= cap - full_tol and j_h > 0:
                        mode, j, q0 = 3, 0, order
                        s = max(0.0, cap - order)
                    elif r_p <= recv < r_sup and order >= o_min and s_prev >= cap - full_tol and j_mid > 0:
                        mode, j, q0 = 4, 0, order
                        s = max(0.0, cap - order)
                    else:
                        mode = 0
                elif mode == 4:
                    j += 1
                    if recv < r_p or recv >= r_sup or order != q0 or j >= j_mid:
                        mode = 0
                    elif j > h_mid:
                        s = max(0.0, s - d_mid)
                elif mode == 3:
                    j += 1
                    if recv >= r_p or order != q0 or j >= j_h:
                        mode = 0
                elif mode == 1:
                    j += 1
                    if recv < r_sup or order < o_min or j > j_max:
                        mode = 0
                    elif j <= hold:
                        pass
                    elif prod >= p_hi and j >= j_g:
                        s = min(cap, s + g)
                    else:
                        s = max(0.0, s - d)
                else:
                    mode = 0
                last_prod = prod
            else:
                if prev_order > 0 and mode in (3, 4):
                    mode = 0
                if prev_order > 0 and mode == 1:
                    mode, k = 2, 0
                elif mode == 2:
                    k += 1
                if mode == 2 and prod < 0.9:
                    mode = 0
                if mode == 2:
                    step = ret[k] if (k < len(ret) and last_prod >= 0.9) else p_r
                    s = min(cap, s + step)
                    if s >= cap:
                        mode = 0
            prev_order = order
            if mode in (1, 2, 3, 4):
                new[t] = s
            s_prev = new[t]
        res["inventory_supplier"] = np.clip(new, 0.0, cap)
        return res
    return apply


_LAYERS["sc_sup_hirecv"] = _make_sc_sup_hirecv()
