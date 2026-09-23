"""Schedule generators. Day 1: the fixed-length pilot (plan §5). Later: contrasts, long run, test-mimic.

All schedules are plain lists of action dicts with every control inside its bounds.
"""
import numpy as np

from kitmeta import load

# Pilot segment lengths (r, p, r) per prior scale class -- plan §5 table.
PILOT_SEGMENTS = {"FAST": (80, 60, 80), "MEDIUM": (100, 60, 120), "SLOW": (200, 60, 90)}
# Systems whose hidden reset state is (probably) fixed: y0 re-rolling is pointless there (plan F3).
FIXED_STATE = {"traffic", "ad_auction", "market", "power_grid"}


def clip(meta, action):
    return {c: float(min(hi, max(lo, action[c]))) for c, (lo, hi) in meta["bounds"].items()}


def toward_p(meta, lam):
    """r + lam * (p - r), lam scalar or per-control dict; clipped to bounds."""
    r, p = meta["r"], meta["p"]
    lamd = lam if isinstance(lam, dict) else {c: lam for c in r}
    return clip(meta, {c: r[c] + lamd[c] * (p[c] - r[c]) for c in r})


def pilot(system, klass=None, meta=None):
    meta = meta or load()[system]
    klass = klass or meta["prior_class"]
    a, b, c = PILOT_SEGMENTS[klass]
    r, p = clip(meta, meta["r"]), toward_p(meta, 1.0)
    return [dict(r) for _ in range(a)] + [dict(p) for _ in range(b)] + [dict(r) for _ in range(c)]


def reroll_target(system, census_summary, key_observables=None, width=0.5):
    """Target the census median on the key observables (all observables if not yet known).

    Returns {obs: (center, scale)} or None for fixed-state systems / no census yet.
    """
    if system in FIXED_STATE or system not in census_summary:
        return None
    stats = census_summary[system]["stats"]
    keys = key_observables or list(stats)
    target = {}
    for o in keys:
        st = stats[o]
        scale = st["robust_sd"] if st["robust_sd"] > 0 else st["sd"]
        if scale > 0:
            target[o] = (st["quantiles"]["median"], scale / width)
    return target or None


def random_piecewise(meta, n, rng, hold=(5, 150)):
    """APRBS-style fallback generator (log-uniform holds; r/p family, interior, corners)."""
    out, t = [], 0
    controls = list(meta["bounds"])
    while t < n:
        h = int(np.exp(rng.uniform(np.log(hold[0]), np.log(hold[1]))))
        u = rng.random()
        if u < 0.4:
            action = toward_p(meta, {c: (0.0 if rng.random() < 0.5 else rng.uniform(0.7, 1.0)) for c in controls})
        elif u < 0.85:
            action = {c: float(rng.uniform(*meta["bounds"][c])) for c in controls}
        else:
            action = {c: float(meta["bounds"][c][rng.integers(0, 2)]) for c in controls}
        out.extend([dict(action)] * min(h, n - t))
        t += h
    return out
