

# ---- ad_win_r8_return (PUBLIC_TOP5 R8 candidate): rival capital returns slowly after a high-win hold ----
# On return to the reference action after an unpaced hold with a high win fraction (pulse-like holds), the observed win
# sits above the reference level and decays back over ~10 steps: rivals that retreated while we out-bid them come back
# gradually. State X follows the excess win max(0, win - w0) of unpaced non-reference rows (spend below cap) with time
# constant tau_in; paced or zero-bid rows pull X toward 0. On reference rows X decays with tau_out and win += a * X.
# Appended last, so only win_rate on reference rows changes; spend and conversions are untouched. Any failure returns
# the incumbent output unchanged.
def _make_ad_win_r8_return():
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
            if n == 0 or "win_rate" not in out or "spend" not in out:
                return res
            win = np.asarray(out["win_rate"], dtype=float)
            sp = np.asarray(out["spend"], dtype=float)
            if len(win) != n or len(sp) != n or not (np.all(np.isfinite(win)) and np.all(np.isfinite(sp))):
                return res
            ref = st["ref"]
            tol = float(st.get("tol", 1e-6))
            w0, a = float(st["w0"]), float(st["a"])
            ti, to = float(st["tau_in"]), float(st["tau_out"])
            pace = float(st.get("pace", 0.98))
            if not (ti >= 1.0 and to >= 1.0 and math.isfinite(w0 + a)):
                return res
            new = win.copy()
            X = 0.0
            for t in range(n):
                act = actions[t]
                vals = {c: _val(act, c, ref[c]) for c in ref}
                isref = all(abs(vals[c] - float(ref[c])) <= tol for c in ref)
                if isref:
                    X *= 1.0 - 1.0 / to
                    new[t] = win[t] + a * X
                else:
                    unpaced = vals["bid"] > 0.0 and sp[t] < pace * vals["budget_cap"]
                    drive = max(0.0, win[t] - w0) if unpaced else 0.0
                    X += (drive - X) / ti
            new = np.clip(new, 0.0, 1.0)
            if len(new) == n and np.all(np.isfinite(new)):
                res["win_rate"] = new
        except Exception:
            return dict(out)
        return res
    return apply


_LAYERS['ad_win_r8_return'] = _make_ad_win_r8_return()
