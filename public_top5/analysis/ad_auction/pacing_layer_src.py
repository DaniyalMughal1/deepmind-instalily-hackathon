

# ---- ad_pacing_throttle (PUBLIC_TOP5 R3 candidate): budget pacing throttles the reported win fraction ----
# When the reach-law spend w * p(bid) * Opp exceeds budget_cap, the platform paces participation, so the observed win
# fraction falls toward the effective win s / (p Opp) = w * f with f = min(1, cap / (w p Opp)). The layer re-runs the
# frozen reach law (same parameters and depletion as ad_auction_reach, driven by the same chain win) to get f, and
# returns win_rate * f ** gamma. Spend and conversions are untouched. Any failure returns the incumbent output.
def _make_ad_pacing_throttle():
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

    def throttle(par, win, bid, cap, br, edges):
        c, g, beta, kappa, tau = (float(v) for v in par)
        edges = np.asarray(edges, dtype=float)
        lo, width = edges[:-1], edges[1:] - edges[:-1]
        e = edges ** g
        m = c * (e[1:] - e[:-1])
        A = np.ones(len(m))
        rec = 1.0 / tau
        n = len(win)
        f = np.ones(n)
        for t in range(n):
            cov = np.clip((br[t] - lo) / width, 0.0, 1.0)
            opp = float(np.dot(m * cov, A))
            pr = 1.0 - math.exp(-bid[t] / beta) if bid[t] > 0.0 else 0.0
            w = win[t]
            w = 0.0 if not (w > 0.0) else min(w, 1.0)
            po = pr * opp
            s = min(max(cap[t], 0.0), w * po)
            if w * po > 1e-12:
                f[t] = min(1.0, s / (w * po))
            weff = s / po if po > 1e-12 else 0.0
            A = np.clip(A * (1.0 - min(kappa * weff, 1.0) * cov) + (1.0 - A) * rec, 0.0, 1.0)
        return f

    def apply(st, actions, initial, out):
        res = dict(out)
        try:
            n = len(actions)
            if n == 0 or "win_rate" not in out:
                return res
            win0 = np.asarray(out["win_rate"], dtype=float)
            if len(win0) != n:
                return res
            win = np.where(np.isfinite(win0), win0, 0.0)
            bid = _control(st, actions, "bid")
            cap = _control(st, actions, "budget_cap")
            br = _control(st, actions, "targeting_breadth")
            par = [float(st["par"][k]) for k in ("c", "g", "beta", "kappa", "tau")]
            gam = float(st["gamma"])
            if not all(math.isfinite(v) for v in par + [gam]) or par[4] <= 0 or par[0] <= 0 or gam < 0:
                return res
            f = throttle(par, win, bid, cap, br, st["edges"])
            new = win0 * np.clip(f, 0.0, 1.0) ** gam
            if len(new) == n and np.all(np.isfinite(new)):
                res["win_rate"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_pacing_throttle'] = _make_ad_pacing_throttle()
