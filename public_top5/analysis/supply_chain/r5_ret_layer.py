"""R6 layer source (exec'd by r5 analysis scripts; r5_build.py appends it verbatim to the candidate predict.py): sc_ret_post.
Retail stock after the last order: stores sell at the demand rate while the conveyors that are still clearing restock them,
so retail follows the stock balance R_t = max(0, R_{t-1} + shipments_t - D) on every order-0 step after a load (D = the
reset-drain demand rate, 27.7 per step on every local order-0 hold), starting from the model's retail at the last load step
and using the model's own shipments. Local: every post-load hold (E101A/B, E102A/B, E103L incl. t1241-1315) empties the
store at roughly D per step once transport has cleared; the base instead keeps retail > 0 for up to 80 steps.
Replaces inventory_retail on those rows only (before the retail scale); every other row and observable unchanged."""


def _make_sc_ret_post():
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
        d, w = float(st.get("D", 27.7)), float(st.get("W", 1.0))
        new = ret.copy()
        seen, r = False, 0.0
        for t in range(n):
            a = actions[t] if isinstance(actions[t], dict) else {}
            order = min(max(_nm(a.get("order_quantity"), 0.0), 0.0), 80.0)
            if order > 0:
                seen = True
                r = ret[t]
                continue
            if not seen:
                continue
            r = max(0.0, r + w * ship[t] - d)
            new[t] = r
        res["inventory_retail"] = np.maximum(new, 0.0)
        return res
    return apply


_LAYERS["sc_ret_post"] = _make_sc_ret_post()
