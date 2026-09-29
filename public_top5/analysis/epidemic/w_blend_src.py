


# ---- W epidemic lane: endemic-phase re-parameterisation. Pass 1 = the incumbent SEIRS layer (base_kind, fitted on all
#      rows incl. the reset outbreaks); pass 2 = the same layer with p overridden by p_end (core rates re-fitted on the
#      endemic rows t > 100 of the long runs). Output = (1 - w_t) pass1 + w_t pass2, w_t = wmax * clip((t - t0) / tr, 0, 1).
def _make_epidemic_endblend():
    import math

    import numpy as np

    def apply(st, actions, initial, out):
        base = _LAYERS[st.get("base_kind", "epidemic_seirs_hv2s0")]
        first = base(st, actions, initial, out)
        try:
            n = len(actions)
            p = dict(st["p"])
            p.update(st["p_end"])
            st2 = dict(st)
            st2["p"] = p
            second = base(st2, actions, initial, out)
            t = np.arange(1, n + 1, dtype=float)
            w = float(st["wmax"]) * np.clip((t - float(st["t0"])) / float(st["tr"]), 0.0, 1.0)
            new = dict(first)
            for k in ("daily_cases", "hospital_load"):
                a = np.asarray(first[k], dtype=float)
                b = np.asarray(second[k], dtype=float)
                v = (1.0 - w) * a + w * b
                if v.shape != (n,) or not np.all(np.isfinite(v)):
                    return first
                new[k] = v
            return new
        except Exception:
            return first
    return apply


_LAYERS['epidemic_endblend'] = _make_epidemic_endblend()
