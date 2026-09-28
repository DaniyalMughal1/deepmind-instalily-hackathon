

# ---- ad_spend_r6 (PUBLIC_TOP5 R6 candidate): regime-specific spend laws for the reference and pulse actions ----
# The reach-depletion spend law under-reads the reference hold (steady state after any history) and the pulse holds. Each
# stash layer sits right after ad_auction_reach (win_rate there is still the un-throttled rival win) and runs the same
# reach-depletion law (the ad_auction_reach code) over the whole episode with its own parameters, keeping the path under a
# private key (st["key"]). The swap layer sits last and, on rows whose action lies inside a rule's gate box, moves the
# stashed path into spend. win_rate and conversions are untouched (the funnel keeps the incumbent spend). predict() reads
# only the observable names, so the private keys are inert; on any failure each layer returns the incumbent output.
def _make_ad_spend_r6():
    import math

    import numpy as np

    PREFIX = "_ad_spend_r6"

    def _val(a, c, ref):
        try:
            v = float(a.get(c, ref))
        except (TypeError, ValueError, AttributeError):
            v = float(ref)
        return v if math.isfinite(v) else float(ref)

    def stash(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            key = PREFIX + str(st.get("key", ""))
            new = _LAYERS["ad_auction_reach"](st, actions, initial, dict(out))
            s = np.asarray(new.get("spend"), dtype=float)
            if n and len(s) == n and np.all(np.isfinite(s)):
                res[key] = s
        except Exception:
            res = dict(out)
        return res

    def swap(st, actions, initial, out):
        res = {k: v for k, v in out.items() if not str(k).startswith(PREFIX)}
        try:
            n = len(actions)
            if "spend" not in res or n == 0:
                return res
            spend = np.asarray(res["spend"], dtype=float).copy()
            tol = float(st.get("tol", 1e-6))
            for rule in st.get("rules", []):
                s = out.get(PREFIX + str(rule.get("key", "")))
                if s is None:
                    continue
                s = np.asarray(s, dtype=float)
                if len(s) != n or not np.all(np.isfinite(s)):
                    continue
                m = np.ones(n, dtype=bool)
                for c, (lo, hi) in rule["gate"].items():
                    ref = st.get("ref", {}).get(c, lo)
                    x = np.array([_val(a, c, ref) for a in actions], dtype=float)
                    m &= (x >= float(lo) - tol) & (x <= float(hi) + tol)
                spend = np.where(m, s, spend)
            if len(spend) == n and np.all(np.isfinite(spend)):
                res["spend"] = spend
        except Exception:
            return {k: v for k, v in out.items() if not str(k).startswith(PREFIX)}
        return res
    return stash, swap


_LAYERS['ad_spend_r6_stash'], _LAYERS['ad_spend_r6_swap'] = _make_ad_spend_r6()
