"""Compare a variant folder with its base on test-like 4,000-step schedules (identity parity + bite check).

  .venv/bin/python public_top5/tools/knobcheck.py --system hospital_queue --base models/release/st4/hospital_queue \
      --variant models/release/top5/R1/hospital_queue [--identity] [--episodes 12]

Episodes: build/_runner.py schedule() with census-range initial readings (seeded). For each observable prints the
fraction of steps changed, mean |delta|, mean |delta| / local sigma (static/kit_meta sigma if present, else the
observable's cross-episode SD), and the base mean level. --identity exits 1 unless every output is bit-identical.
Exit 2 if the variant changes nothing at all (a silently skipped layer reads as "no effect" on the leaderboard).
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "build"))
from _runner import schedule  # noqa: E402


def load(folder, name):
    spec = importlib.util.spec_from_file_location(name, str(ROOT / folder / "predict.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--identity", action="store_true")
    ap.add_argument("--episodes", type=int, default=12)
    ap.add_argument("--seed", type=int, default=20260927)
    a = ap.parse_args()
    meta = json.loads((ROOT / "static" / "kit_meta.json").read_text())[a.system]
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())[a.system]["stats"]
    obs = meta["observables"]
    rng = np.random.default_rng(a.seed)
    b, v = load(a.base, "kc_base"), load(a.variant, "kc_var")
    deltas = {k: [] for k in obs}
    levels = {k: [] for k in obs}
    changed_any = False
    for _ in range(a.episodes):
        initial = {k: float(rng.uniform(census[k]["quantiles"]["min"], census[k]["quantiles"]["max"])) for k in obs}
        sched = schedule(meta, 4000, rng)
        rb = b.predict(dict(initial), list(sched), {})
        rv = v.predict(dict(initial), list(sched), {})
        for k in obs:
            yb = np.array([r[k] for r in rb])
            yv = np.array([r[k] for r in rv])
            deltas[k].append(yv - yb)
            levels[k].append(yb)
            changed_any |= bool(np.any(yv != yb))
    report = {}
    for k in obs:
        d = np.concatenate(deltas[k])
        lv = np.concatenate(levels[k])
        sig = float(np.std(lv)) or 1.0
        report[k] = {"frac_changed": round(float(np.mean(d != 0)), 4), "mean_abs_delta": round(float(np.mean(np.abs(d))), 5),
                     "mean_abs_delta_over_sd": round(float(np.mean(np.abs(d)) / sig), 4),
                     "mean_delta": round(float(np.mean(d)), 5), "base_mean": round(float(np.mean(lv)), 4)}
    sys.stdout.write(json.dumps({"system": a.system, "variant": a.variant, "changed_any": changed_any,
                                 "per_obs": report}, indent=1) + "\n")
    if a.identity:
        sys.exit(0 if not changed_any else 1)
    sys.exit(0 if changed_any else 2)


if __name__ == "__main__":
    main()
