

# ---- ad_conv_funnel (PUBLIC_TOP5 R4 candidate): conversions from a per-audience purchase funnel ----
# Replaces conversions only. Driven by the final spend output and the actions: the frozen reach law (same parameters as
# ad_auction_reach) is replayed on that spend to recover each audience bin's availability A and share of impressions.
# Per bin: impressions = spend / price(bid) x share; purchase starts = impressions x eff(bin) x (u + (1-u) P) x C, where
# P is a preparation stock raised by exposure (broad introduction primes later follow-up) and C is the convertible pool
# (converted customers take time to become available again). Started purchases complete after a fulfillment delay
# (kernel, dead time 2 steps) and then compete for a saturating fulfillment capacity F in work units, with work per
# purchase rising with audience breadth. Any failure returns the incumbent output unchanged.
def _make_ad_conv_funnel():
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

    def _kernel(knots, vals, dmax):
        d = np.arange(dmax)
        h = np.interp(d, np.asarray(knots, dtype=float), np.abs(np.asarray(vals, dtype=float)), left=0.0, right=0.0)
        h[d < 2] = 0.0
        s = float(h.sum())
        if not (s > 0.0) or not math.isfinite(s):
            return None
        return h / s

    def funnel(st, spend, bid, cap, br):
        c, g, beta, kappa, tau = (float(st["reach"][k]) for k in ("c", "g", "beta", "kappa", "tau"))
        cp = st["conv"]
        e0, a, u, alpha, delta = (float(cp[k]) for k in ("e0", "a", "u", "alpha", "delta"))
        F, b, hs, bp, kc, tc = (float(cp[k]) for k in ("F", "b", "hs", "bp", "kc", "tc"))
        dmax = int(st["dmax"])
        h = _kernel(st["knots"], cp["h"], dmax)
        if h is None or tau <= 0 or tc <= 0 or bp <= 0 or beta <= 0 or F <= 0:
            return None
        edges = np.asarray(st["edges"], dtype=float)
        lo, width = edges[:-1], edges[1:] - edges[:-1]
        mid = 0.5 * (edges[:-1] + edges[1:])
        ee = edges ** g
        m = c * (ee[1:] - ee[:-1])
        eff = e0 * np.exp(-a * mid)
        w = np.exp(b * mid)
        nb = len(m)
        n = len(spend)
        A = np.ones(nb)
        P = np.zeros(nb)
        C = np.ones(nb)
        rec, rc = 1.0 / tau, 1.0 / tc
        starts = np.zeros((n, nb))
        for t in range(n):
            cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
            mc = m * cov * A
            opp = float(mc.sum())
            bt = bid[t]
            pr = 1.0 - math.exp(-bt / beta) if bt > 0.0 else 0.0
            s = min(max(spend[t], 0.0), max(cap[t], 0.0)) if bt > 0.0 else 0.0
            po = pr * opp
            weff = s / po if po > 1e-12 else 0.0
            if opp > 1e-12 and bt > 0.0:
                price = 1.0 - math.exp(-bt / bp)
                imp = s / price if price > 1e-12 else 0.0
                stt = (imp / opp) * mc * eff * (u + (1.0 - u) * P) * C
            else:
                stt = np.zeros(nb)
            starts[t] = stt
            P = np.clip(P + alpha * (weff * cov * A) * (1.0 - P) - delta * P, 0.0, 1.0)
            C = np.clip(C - kc * stt / m + (1.0 - C) * rc, 0.0, 1.0)
            A = np.clip(A * (1.0 - min(kappa * min(weff, 1.0), 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
        ready = np.zeros_like(starts)
        for d in range(2, min(dmax, n)):
            if h[d] > 0.0:
                ready[d:] += h[d] * starts[:n - d]
        out = np.zeros(n)
        back = np.zeros(nb)
        for t in range(n):
            q = back + ready[t]
            work = float(q @ w)
            if work <= 1e-12:
                back = q
                continue
            served = min(work, F * work / (work + hs))
            phi = served / work
            out[t] = phi * float(q.sum())
            back = (1.0 - phi) * q
        return out

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "spend" not in out or "conversions" not in out:
                return res
            spend = np.asarray(out["spend"], dtype=float)
            if len(spend) != n or not np.all(np.isfinite(spend)):
                return res
            bid = _control(st, actions, "bid")
            cap = _control(st, actions, "budget_cap")
            br = _control(st, actions, "targeting_breadth")
            new = funnel(st, spend, bid, cap, br)
            if new is None or len(new) != n or not np.all(np.isfinite(new)):
                return res
            new = np.clip(new, 0.0, float(st.get("hi", 1e9)))
            blend = float(st.get("blend", 1.0))
            if not (0.0 <= blend <= 1.0):
                return res
            base = np.asarray(out["conversions"], dtype=float)
            res["conversions"] = blend * new + (1.0 - blend) * base
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_conv_funnel'] = _make_ad_conv_funnel()
