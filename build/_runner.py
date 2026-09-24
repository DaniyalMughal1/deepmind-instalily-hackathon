"""Run one submission folder the way the scorer would (executed by harness.py).

Invoked in a fresh Python 3.12 process with the pinned scoring dependencies:
  python _runner.py <folder> <system> <kit_meta.json> <n_episodes> <seed> [static_dir] [--expect-primary]
Prints one JSON line with timing, peak memory, failures and per-case results.
Tier check: when predict.py exposes forecast() and its loaded _MODEL, every case is classified as "primary" (output
identical to forecast() on the same inputs), "fallback" (identical to held persistence) or "other". With
--expect-primary, any non-primary synthetic or census-initial episode is a failure (no silent fallback).
"""
import importlib.util
import json
import math
import resource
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


def tier(module, result, initial, sched):
    model = getattr(module, "_MODEL", None)
    if not hasattr(module, "forecast") or model is None or not isinstance(result, list) or not result:
        return "n/a"
    keys = list(initial)
    persist = [0.0 if not math.isfinite(float(initial[k])) else float(initial[k]) for k in keys]
    if all([row[k] for k in keys] == persist for row in result):
        return "fallback"
    try:
        direct = module.forecast(model, list(sched), dict(initial))
        if all(float(direct[k][i]) == row[k] for i, row in enumerate(result) for k in keys):
            return "primary"
    except Exception:
        pass
    return "other"


def peak_mb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(r / (1024 * 1024) if sys.platform == "darwin" else r / 1024, 1)


def main():
    args = [a for a in sys.argv[1:] if a != "--expect-primary"]
    expect_primary = "--expect-primary" in sys.argv
    folder, system, meta_path, n_episodes, seed = args[0], args[1], args[2], int(args[3]), int(args[4])
    static_dir = args[5] if len(args) > 5 else None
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
    census_path = Path(static_dir) / "census_summary.json" if static_dir else None
    if census_path and census_path.is_file():            # realistic initial readings from the reset census
        st = json.loads(census_path.read_text())[system]["stats"]
        for e in range(10):
            initial = {k: float(rng.uniform(st[k]["quantiles"]["min"], st[k]["quantiles"]["max"])) for k in obs}
            cases.append((f"census{e}", initial, schedule(meta, 4000, rng)))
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

    failures, times, tiers = [], [], {}
    for name, initial, sched in cases:
        snapshot = json.dumps([initial, sched[:3]], sort_keys=True)
        t1 = time.monotonic()
        res = None
        try:
            res = module.predict(dict(initial), list(sched), ctx)
            err = check(res, initial, len(sched))
        except Exception:
            err = "raised: " + traceback.format_exc(limit=3)
        times.append(time.monotonic() - t1)
        tiers[name] = tier(module, res, initial, sched)
        if expect_primary and (name.startswith("episode") or name.startswith("census")) and tiers[name] != "primary":
            err = (err or "") + f" | tier {tiers[name]} (expected primary)"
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
        "peak_mb": peak_mb(),
        "tiers": {t: sum(1 for v in tiers.values() if v == t) for t in sorted(set(tiers.values()))},
        "adversarial_tiers": {k: v for k, v in tiers.items() if not (k.startswith("episode") or k.startswith("census"))},
        "cases": len(cases),
        "failures": failures,
    }))


if __name__ == "__main__":
    main()
