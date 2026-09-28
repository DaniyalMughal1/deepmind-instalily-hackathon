

# ---- ad_win_rival (PUBLIC_TOP5 R4 candidate): auction win from per-audience rival pressure ----
# Replaces win_rate only (spend and conversions untouched); placed after ad_auction_reach and before ad_pacing_throttle,
# so the frozen throttle paces this win. Rival capital leaves the audience bins we target and returns when we leave:
# per bin R_i relaxes toward 1 - lam cov_i (tau when falling, tau_up when rising) from R_i = 1 at reset. Bin win
# w_i = wmax (1 - exp(-(bid / (s R_i))^k)); win = sum_i share_i w_i x exp(-gam (breadth - 0.55)), where share_i is the
# bin's share of reachable opportunities from the frozen reach law replayed on the spend output. Any failure returns the
# incumbent output unchanged.
def _make_ad_win_rival():
    import math

    import numpy as np

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def _control(st, actions, c):
        lo, hi = st["bounds"][c]
        ref = st["ref"][c]
        vals = []
        for a in actions:
            try:
                v = a.get(c)
            except AttributeError:
                v = None
            vals.append(min(max(_num(v, ref), lo), hi))
        return np.array(vals, dtype=float)

    def rival(st, spend, bid, cap, br):
        c, g, beta, kappa, tau = (float(st["reach"][k]) for k in ("c", "g", "beta", "kappa", "tau"))
        wp = st["win"]
        wmax, s, k, gam, lam, tr, tu = (float(wp[q]) for q in ("wmax", "s", "k", "gam", "lam", "tau", "tau_up"))
        if tau <= 0 or tr <= 0 or tu <= 0 or s <= 0 or beta <= 0:
            return None
        edges = np.asarray(st["edges"], dtype=float)
        lo, width = edges[:-1], edges[1:] - edges[:-1]
        ee = edges ** g
        m = c * (ee[1:] - ee[:-1])
        nb = len(m)
        n = len(spend)
        A = np.ones(nb)
        R = np.ones(nb)
        rec = 1.0 / tau
        out = np.zeros(n)
        for t in range(n):
            cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
            mc = m * cov * A
            opp = float(mc.sum())
            bt = bid[t]
            pr = 1.0 - math.exp(-bt / beta) if bt > 0.0 else 0.0
            sp = min(max(spend[t], 0.0), max(cap[t], 0.0)) if bt > 0.0 else 0.0
            po = pr * opp
            weff = min(sp / po, 1.0) if po > 1e-12 else 0.0
            if bt > 0.0 and opp > 1e-12:
                wb = wmax * (1.0 - np.exp(-(bt / (s * np.maximum(R, 1e-3))) ** k))
                out[t] = float(np.dot(mc / opp, wb)) * math.exp(-gam * (br[t] - 0.55))
            req = 1.0 - lam * cov if bt > 0.0 else np.ones(nb)
            R = R + (req - R) * np.where(req < R, 1.0 / tr, 1.0 / tu)
            A = np.clip(A * (1.0 - min(kappa * weff, 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
        return out

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "spend" not in out or "win_rate" not in out:
                return res
            spend = np.asarray(out["spend"], dtype=float)
            if len(spend) != n or not np.all(np.isfinite(spend)):
                return res
            bid = _control(st, actions, "bid")
            cap = _control(st, actions, "budget_cap")
            br = _control(st, actions, "targeting_breadth")
            new = rival(st, spend, bid, cap, br)
            if new is None or len(new) != n or not np.all(np.isfinite(new)):
                return res
            new = np.clip(new, 0.0, 1.0)
            blend = float(st.get("blend", 1.0))
            if not (0.0 <= blend <= 1.0):
                return res
            base = np.asarray(out["win_rate"], dtype=float)
            res["win_rate"] = blend * new + (1.0 - blend) * base
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_win_rival'] = _make_ad_win_rival()
