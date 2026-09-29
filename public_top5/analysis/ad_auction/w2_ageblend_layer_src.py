

# ---- ad_spend_ageblend (PUBLIC_TOP5 W2 candidate): long interior holds settle on the reference-law spend level ----
# Sits right before ad_spend_r6_swap, where out['spend'] is the reach-law spend and out['_ad_spend_r6ref'] the stashed
# reference-law path. On rows outside the reference (bid, breadth) and outside the pulse box, with bid > 0 and the
# reach-law spend below the per-tick cap, spend becomes (1 - w) reach + w ref with w = wmax (1 - exp(-age / tau)), age =
# steps since the action last changed. Fresh-state transients keep the reach law (it fits them); long holds move to the
# reference law, whose steady state matches the only long interior local hold (3.25/60/0.663, 300 steps: truth 21.9,
# reference law 21.5, reach law 23.5). Optional st['gate'] {control: [lo, hi]} limits the rows further. win_rate and conversions are untouched. Any failure returns the incumbent output.
def _make_ad_spend_ageblend():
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
            key = str(st.get("src", "_ad_spend_r6ref"))
            if n == 0 or "spend" not in out or key not in out:
                return res
            sp = np.asarray(out["spend"], dtype=float)
            alt = np.asarray(out[key], dtype=float)
            if len(sp) != n or len(alt) != n or not (np.all(np.isfinite(sp)) and np.all(np.isfinite(alt))):
                return res
            ref = st["ref"]
            tol = float(st.get("tol", 1e-6))
            wmax, tau = float(st["wmax"]), float(st["tau"])
            box = st["pulse_box"]
            if not (0.0 <= wmax <= 1.0 and tau >= 1.0):
                return res
            new = sp.copy()
            age = 0
            prev = None
            for t in range(n):
                act = actions[t]
                v = {c: _val(act, c, ref[c]) for c in ref}
                key_t = (v["bid"], v["budget_cap"], v["targeting_breadth"])
                age = age + 1 if key_t == prev else 1
                prev = key_t
                isref = abs(v["bid"] - float(ref["bid"])) <= tol and abs(v["targeting_breadth"] - float(ref["targeting_breadth"])) <= tol
                inbox = all(float(box[c][0]) - tol <= v[c] <= float(box[c][1]) + tol for c in box)
                cap = min(max(v["budget_cap"], 0.0), 100.0)
                if isref or inbox or v["bid"] <= 0.0 or sp[t] >= cap - 1e-9:
                    continue
                if any(not (float(lo) - tol <= v[c] <= float(hi) + tol) for c, (lo, hi) in st.get("gate", {}).items()):
                    continue
                w = wmax * (1.0 - math.exp(-age / tau))
                new[t] = min(max((1.0 - w) * sp[t] + w * alt[t], 0.0), cap)
            if len(new) == n and np.all(np.isfinite(new)):
                res["spend"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_spend_ageblend'] = _make_ad_spend_ageblend()
