"""R7/R8 layer source (exec'd by r7 analysis scripts; r7_build.py appends it verbatim to the candidate predict.py): sc_ret_bal.
Retail stock balance on every row: shipments are the arrivals at the retailer and stores sell at the demand rate D, so
R_t = max(0, R_{t-1} + W * shipments_t - D) from the reset reading (local: dR - shipments has median -27 on every run,
q10-q90 -36..-17). The balance uses the model's own shipments (order-0 zeros, clearing and throughput floors already
applied), so wherever arrivals stay below demand the store is empty. MODE "cap": retail = min(model retail, balance + SLACK)
(only lowers the model); MODE "set": retail = balance. T_MIN: first step index the layer may change.
Replaces inventory_retail only (before the retail scale); every other observable unchanged."""


def _make_sc_ret_bal():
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
        d, w, slack = float(st.get("D", 27.7)), float(st.get("W", 1.0)), float(st.get("SLACK", 0.0))
        t_min, mode = int(st.get("T_MIN", 0)), str(st.get("MODE", "cap"))
        initial = initial if isinstance(initial, dict) else {}
        r = min(max(_nm(initial.get("inventory_retail"), ret[0] if n else 0.0), 0.0), 1e6)
        bal = np.empty(n)
        for t in range(n):
            r = max(0.0, r + w * max(ship[t], 0.0) - d)
            bal[t] = r
        new = np.minimum(ret, bal + slack) if mode == "cap" else bal
        tt = np.arange(n)
        res["inventory_retail"] = np.maximum(np.where(tt >= t_min, new, ret), 0.0)
        return res
    return apply
