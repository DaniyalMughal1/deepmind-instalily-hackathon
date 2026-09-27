"""Test-like schedule generators for hospital_queue analysis (category_mimic ported from the shadow lab's
src/schedules.py, read-only copy) plus the production build/_runner.schedule. Library only."""
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
META = json.loads((ROOT / "static" / "kit_meta.json").read_text())["hospital_queue"]
CTRL = list(META["bounds"])


def clip(a):
    return {c: float(min(hi, max(lo, a[c]))) for c, (lo, hi) in META["bounds"].items()}


def toward_p(lam):
    r, p = META["r"], META["p"]
    lamd = lam if isinstance(lam, dict) else {c: lam for c in r}
    return clip({c: r[c] + lamd[c] * (p[c] - r[c]) for c in r})


def category_mimic(kind, n, rng):
    r = clip(dict(META["r"]))
    rand_level = lambda: {c: float(rng.uniform(*META["bounds"][c])) for c in CTRL}  # noqa: E731
    out = []
    if kind == "sustained":
        while len(out) < n:
            level = [r, toward_p(float(rng.uniform(0, 1))), rand_level()][int(rng.integers(0, 3))]
            out += [dict(level)] * int(rng.integers(800, 2000))
    elif kind == "order":
        blocks = [(rand_level(), int(np.exp(rng.uniform(np.log(100), np.log(600))))) for _ in range(3)]
        while len(out) < n:
            for i in rng.permutation(3):
                out += [dict(blocks[i][0])] * blocks[i][1]
            out += [dict(r)] * int(rng.integers(50, 300))
    elif kind == "recovery":
        while len(out) < n:
            out += [dict(toward_p({c: float(rng.uniform(0.7, 1.0)) for c in CTRL}))] * int(np.exp(rng.uniform(np.log(10), np.log(150))))
            out += [dict(r)] * int(np.exp(rng.uniform(np.log(20), np.log(600))))
    elif kind == "composition":
        cur = dict(r)
        while len(out) < n:
            change = rng.choice(CTRL, size=1 if rng.random() < 0.5 else len(CTRL), replace=False)
            lvl = rand_level()
            cur = {c: (lvl[c] if c in change else cur[c]) for c in CTRL}
            out += [dict(cur)] * int(np.exp(rng.uniform(np.log(50), np.log(400))))
    return [clip(a) for a in out[:n]]


def bank(n_per=25, n=4000, seed=5150):
    out = []
    for ci, kind in enumerate(("sustained", "order", "recovery", "composition")):
        for i in range(n_per):
            rng = np.random.default_rng(seed + 1000 * ci + i)
            init = {"wait_time": float(rng.uniform(2, 5)), "queue": float(rng.uniform(30, 70)),
                    "discharges": float(rng.uniform(8, 15))}
            out.append((kind, init, category_mimic(kind, n, rng)))
    return out


def U_of(actions):
    return np.array([[a[c] for c in CTRL] for a in actions])
