

# ---- PUBLIC_TOP5_PUSH supply_chain W lane: sc_ret_load (retail stock balance on loads that start from an empty store) ----
# When a load starts while the store is empty (final model retail < EPS on the step before the onset), retail is a stock:
# R_t = max(0, R_{t-1} + shipments_t - D(receiving_t) - K * R_{t-1}), from 0 at the onset, using the model's own shipments.
# D(r) = D_LO + (D_HI - D_LO) * clip((r - R_LO) / (R_HI - R_LO), 0, 1): the stores sell ~16 per step while the terminal is
# thinly staffed (pulse loads, receiving 0.35: truth rises ~3 per step from 0 with shipments ~19; P1 t101, E103L t101/t652/
# t937) and ~27.7 at full staffing (E101A/B, E102A/B); K * R is the sales growth with the stock (plateaus in long loads).
# After the last order the same balance continues on order-0 steps (post-load drain seeded from the law instead of the
# model's 0) for at most K_POST steps or until the store is empty. After J_MAX load steps the law hands back to the model:
# output = model + (law - model at hand-back) * exp(-(j - J_MAX) / TAU) for the rest of the load. POST_ONLY (with EPS very
# large, i.e. every load): load rows keep the model and only the post-load balance runs, seeded from the model's last load row. Applied after the retail scale (truth units). Replaces
# inventory_retail on those rows only; every other row and observable unchanged.
def _make_sc_ret_load():
    def _nm(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        res = {k: np.array(v, float).copy() for k, v in out.items()}
        if "inventory_retail" not in res or "shipments" not in res:
            return res
        ret = np.where(np.isfinite(res["inventory_retail"]), res["inventory_retail"], 0.0)
        ship = np.where(np.isfinite(res["shipments"]), res["shipments"], 0.0)
        n = len(actions)
        eps, k = float(st.get("EPS", 1.0)), float(st.get("K", 0.0))
        d_lo, d_hi = float(st.get("D_LO", 16.0)), float(st.get("D_HI", 27.7))
        r_lo, r_hi = float(st.get("R_LO", 0.35)), float(st.get("R_HI", 1.2))
        k_post, j_max, w = int(st.get("K_POST", 0)), int(st.get("J_MAX", 10 ** 9)), float(st.get("W", 1.0))
        r_cap, tau = float(st.get("R_CAP", 1e9)), max(float(st.get("TAU", 20.0)), 1e-6)
        off, jf = 0.0, 0
        post_only = bool(st.get("POST_ONLY", False))
        initial = initial if isinstance(initial, dict) else {}
        r_init = _nm(initial.get("inventory_retail"), 0.0)
        new = ret.copy()
        mode, r, j, kk, prev_order = 0, 0.0, 0, 0, 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            recv = min(max(_nm(a.get("receiving_effort"), 1.5), 0.0), 1.5)
            if order > 0:
                if prev_order <= 0:
                    pre = ret[t - 1] if t > 0 else r_init
                    if pre < eps:
                        mode, r, j = 1, 0.0, 0
                    else:
                        mode = 0
                elif mode == 1:
                    j += 1
                    if j >= j_max:
                        mode, off, jf = 3, r - ret[t - 1], 0
                elif mode == 3:
                    jf += 1
                elif mode == 2:
                    mode = 0
            else:
                if mode == 3:
                    mode = 0
                if prev_order > 0 and mode == 1:
                    mode, kk = 2, 0
                elif mode == 2:
                    kk += 1
                if mode == 2 and (kk >= k_post or r <= 0.0):
                    mode = 0
            prev_order = order
            if mode == 0:
                continue
            if mode == 3:
                new[t] = max(0.0, ret[t] + off * math.exp(-jf / tau))
                continue
            if mode == 1 and post_only:
                r = ret[t]
                continue
            dd = d_lo + (d_hi - d_lo) * min(max((recv - r_lo) / max(r_hi - r_lo, 1e-9), 0.0), 1.0)
            r = min(r_cap, max(0.0, r + ship[t] - dd - k * r))
            new[t] = w * r + (1.0 - w) * ret[t]
        res["inventory_retail"] = np.maximum(new, 0.0)
        return res
    return apply


_LAYERS["sc_ret_load"] = _make_sc_ret_load()
