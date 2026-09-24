"""Run one submission folder the way the scorer would (executed by harness.py).

Invoked in a fresh Python 3.12 process with the pinned scoring dependencies:
  python _runner.py <folder> <system> <kit_meta.json> <n_episodes> <seed> [static_dir]
Prints one JSON line with timing, failures and per-case results.
"""
import importlib.util
import json
import math
import sys
import time
import traceback
from pathlib import Path

import numpy as np


def schedule(meta, n, rng):
    """Piecewise-constant test-like schedule: r / pulse-toward-p / interior levels, log-uniform holds."""
    bounds, r, p = meta["bounds"], meta["r"], meta["p"]
    out, t = [], 0
    while t < n:
        hold = int(np.exp(rng.uniform(np.log(5), np.log(400))))
        kind = rng.random()
        action = {}
        for c, (lo, hi) in bounds.items():
            if kind < 0.35:
                v = r[c]
            elif kind < 0.7:
                v = r[c] + rng.uniform(0.7, 1.0) * (p[c] - r[c])
            else:
                v = rng.uniform(lo, hi)
            action[c] = float(min(hi, max(lo, v)))
        out.extend([action] * min(hold, n - t))
        t += hold
    return out


def context_for(system, meta, static_dir=None):
    """The 7 official keys. Real brief/documents are used once gw.py fetch-static has saved them."""
    brief, documents = {"system_id": system}, []
    if static_dir:
        d = Path(static_dir) / system
        if (d / "brief.json").is_file():
            full = json.loads((d / "brief.json").read_text())
            if "forecast_context" in full:          # the gateway ships the exact scoring context
                return full["forecast_context"]
            brief = full
        if (d / "documents.json").is_file():
            documents = json.loads((d / "documents.json").read_text())
    return {
        "protocol": "harness", "revision": "local", "family": system,
        "observables": list(meta["observables"]),
        "intervention_bounds": {c: list(b) for c, b in meta["bounds"].items()},
        "brief": brief, "documents": documents,
    }


def check(result, initial, n):
    if not isinstance(result, list) or len(result) != n:
        return f"expected list of {n}, got {type(result).__name__} len={getattr(result, '__len__', lambda: '?')()}"
    keys = set(initial)
    for i, row in enumerate(result):
        if not isinstance(row, dict) or set(row) != keys:
            return f"row {i}: keys {sorted(row) if isinstance(row, dict) else type(row).__name__} != {sorted(keys)}"
        for k, v in row.items():
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
                return f"row {i} {k}: non-finite or non-float {v!r}"
    return None


def main():
    folder, system, meta_path, n_episodes, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
    static_dir = sys.argv[6] if len(sys.argv) > 6 else None
    meta = json.load(open(meta_path))[system]
    t0 = time.monotonic()
    spec = importlib.util.spec_from_file_location("predict", f"{folder}/predict.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    load_s = time.monotonic() - t0
    ctx = context_for(system, meta, static_dir)
    rng = np.random.default_rng(seed)
    obs = meta["observables"]
    cases = []
    for e in range(n_episodes):
        initial = {k: float(abs(rng.normal(10.0, 5.0))) for k in obs}
        cases.append((f"episode{e}", initial, schedule(meta, 4000, rng)))
    base = schedule(meta, 300, rng)
    adversarial = {
        "initial_nan": ({k: float("nan") for k in obs}, base),
        "initial_zero": ({k: 0.0 for k in obs}, base),
        "initial_negative": ({k: -1.0 for k in obs}, base),
        "initial_one": ({k: 1.0 for k in obs}, base),
        "initial_huge": ({k: 1e9 for k in obs}, base),
        "n1": ({k: 5.0 for k in obs}, base[:1]),
        "n5000": ({k: 5.0 for k in obs}, schedule(meta, 5000, rng)),
        "int_actions": ({k: 5.0 for k in obs}, [{c: int(round(v)) if meta["bounds"][c][0] <= round(v) <= meta["bounds"][c][1] else v
                                                 for c, v in a.items()} for a in base]),
        "extra_action_key": ({k: 5.0 for k in obs}, [dict(a, unexpected_control=0.5) for a in base]),
    }
    for name, (initial, sched) in adversarial.items():
        cases.append((name, initial, sched))

    failures, times = [], []
    for name, initial, sched in cases:
        snapshot = json.dumps([initial, sched[:3]], sort_keys=True)
        t1 = time.monotonic()
        try:
            res = module.predict(dict(initial), list(sched), ctx)
            err = check(res, initial, len(sched))
        except Exception:
            err = "raised: " + traceback.format_exc(limit=3)
        times.append(time.monotonic() - t1)
        if json.dumps([initial, sched[:3]], sort_keys=True) != snapshot:
            err = (err or "") + " | mutated its inputs"
        if err:
            failures.append({"case": name, "error": err[:600]})
    # Determinism: the same episode twice must give identical output (also catches state leaking between calls).
    name, initial, sched = cases[0]
    try:
        a = module.predict(dict(initial), list(sched), ctx)
        module.predict(dict(cases[1][1]), list(cases[1][2]), ctx)
        b = module.predict(dict(initial), list(sched), ctx)
        if a != b:
            failures.append({"case": "determinism", "error": "episode 0 output changed after another episode ran"})
    except Exception as exc:
        failures.append({"case": "determinism", "error": f"raised: {exc!r}"[:600]})
    episode_time = sum(times[:n_episodes])
    print(json.dumps({
        "system": system, "load_s": round(load_s, 3), "episodes": n_episodes,
        "episode_time_s": round(episode_time, 2),
        "projected_40_s": round(load_s + episode_time * 40 / max(1, n_episodes), 1),
        "max_episode_s": round(max(times[:n_episodes] or [0]), 3),
        "failures": failures,
    }))


if __name__ == "__main__":
    main()
