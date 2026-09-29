

# ---- ad_ref_plateau (PUBLIC_TOP5 W1 candidate): slow approach of reference-hold spend to its long-run plateau ----
# Rows with bid and targeting_breadth at the reference values (any budget_cap; a non-binding cap does not change the
# auction) count a hold age that restarts whenever bid or breadth leaves the reference. Spend on those rows gains
# D * (1 - exp(-age / tau)) and is re-clipped to [0, budget_cap]: local reference holds approach a plateau near 12.75
# from both sides (after pulses 12.6 and rising at age 110, after reset 13.2 and falling at age 90), while the
# reference-law spend settles at 12.27. win_rate and conversions are untouched. Any failure returns the incumbent output.
def _make_ad_ref_plateau():
    import math

    import numpy as np

    def _val(a, c, ref):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        return v if math.isfinite(v) else float(ref)

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "spend" not in out:
                return res
            sp = np.asarray(out["spend"], dtype=float)
            if len(sp) != n or not np.all(np.isfinite(sp)):
                return res
            ref = st["ref"]
            tol = float(st.get("tol", 1e-6))
            D, tau = float(st["D"]), float(st["tau"])
            if not (math.isfinite(D) and math.isfinite(tau) and tau >= 1.0):
                return res
            new = sp.copy()
            age = 0
            for t in range(n):
                act = actions[t]
                b = _val(act, "bid", ref["bid"])
                br = _val(act, "targeting_breadth", ref["targeting_breadth"])
                cap = min(max(_val(act, "budget_cap", ref["budget_cap"]), 0.0), 100.0)
                if b > 0.0 and abs(b - float(ref["bid"])) <= tol and abs(br - float(ref["targeting_breadth"])) <= tol:
                    age += 1
                    new[t] = min(max(sp[t] + D * (1.0 - math.exp(-age / tau)), 0.0), cap)
                else:
                    age = 0
            if len(new) == n and np.all(np.isfinite(new)):
                res["spend"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_ref_plateau'] = _make_ad_ref_plateau()
