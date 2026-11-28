"""Check that submission/ holds exactly the forecasters that produced the public scores, then run each one.

    python scripts/verify_submission.py            # hash check + one 4,000-step forecast per system
    python scripts/verify_submission.py --hash-only

1. Hash check: every submission/<system>/ folder must have the same folder hash that
   subs/ledger.jsonl recorded for the scored upload (same algorithm as build/make.py).
2. Smoke run: import each predict.py in-process and forecast one 4,000-step schedule built
   only from the public control bounds (static/kit_meta.json), starting from the median reset
   reading. Every row must contain every observable, be finite, and not be the persistence
   fallback that each predict.py returns on an internal error.
   This checks that the shipped code runs offline; it is not a score.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

STATE = json.loads((ROOT / "public_top5" / "state.json").read_text())
META = json.loads((ROOT / "static" / "kit_meta.json").read_text())


def schedule(meta, n=4000):
    r, p = meta["r"], meta["p"]
    acts = []
    for t in range(n):
        phase = (t // 500) % 4                  # 500 recover, 500 pulse, 500 recover, 500 half-pulse ...
        w = {0: 0.0, 1: 1.0, 2: 0.0, 3: 0.5}[phase]
        acts.append({c: r[c] + w * (p[c] - r[c]) for c in meta["controls"]})
    return acts


CENSUS = json.loads((ROOT / "static" / "census_summary.json").read_text())


def initial(system):
    """Median reset reading per observable, from the 60-reset census (static/census_summary.json)."""
    stats = CENSUS[system]["stats"]
    return {o: stats[o]["quantiles"]["median"] for o in META[system]["observables"]}


def run(system):
    folder = ROOT / "submission" / system
    spec = importlib.util.spec_from_file_location(f"sub_{system}", folder / "predict.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    meta = META[system]
    ctx = {"protocol": "local", "revision": "local", "family": system, "observables": meta["observables"],
           "intervention_bounds": meta["bounds"], "brief": "", "documents": []}
    acts = schedule(meta)
    t0 = time.perf_counter()
    y0 = initial(system)
    out = mod.predict(dict(y0), acts, ctx)
    dt = time.perf_counter() - t0
    ok = len(out) == len(acts) and all(
        set(row) >= set(meta["observables"]) and all(math.isfinite(float(row[o])) for o in meta["observables"])
        for row in out)
    # every predict.py falls back to persistence on any internal failure; make sure that did not happen
    primary = any(abs(float(row[o]) - y0[o]) > 1e-9 for row in out for o in meta["observables"])
    return ok and primary, dt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hash-only", action="store_true")
    args = ap.parse_args()
    failures = 0
    for system, rec in sorted(STATE["systems"].items()):
        sha_ok = folder_sha(ROOT / "submission" / system) == rec["folder_sha"]
        line = f"{system:17s} score {rec['score']:.4f}  hash {'OK ' if sha_ok else 'BAD'}"
        if not args.hash_only:
            ok, dt = run(system)
            line += f"  forecast {'OK ' if ok else 'BAD'} ({dt:4.2f} s for 4,000 steps)"
            failures += not ok
        failures += not sha_ok
        print(line)
    print(f"mean public score of these folders: {STATE['mean']:.5f}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
