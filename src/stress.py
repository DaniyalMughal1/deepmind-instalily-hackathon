"""4,000-step stress suite for a fitted L2 model (no ground truth needed; plan §7).

  .venv/bin/python src/stress.py --version l2v0
Per system: 10 schedules per category generator + up to 8 constant corner holds, 4,000 steps each.
Flags (prompts to inspect, not automatic rejections):
  nonfinite   any non-finite forecast
  clip_rate   share of forecasts sitting on the soft envelope (lo/hi) -- hard physical bounds excluded
  late_drift  constant corner holds: |mean(3500:4000) - mean(1500:2000)| > 0.5 sigma, per observable the model's own
              sigma, else l2v0's metrics sigma_proxy, else the scoring scale (std over every real run, as
              recipes.system_data); the source is reported in sigma_source
  runtime     projected seconds for 40 episodes
"""
import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from schedules import act, category_mimic  # noqa: E402

L2 = None     # runtime module; chosen by --runtime (l2_predict.py or l1_predict.py)


def load_runtime(name):
    global L2
    spec = importlib.util.spec_from_file_location("rt", ROOT / "runtime" / name)
    L2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(L2)


def score_sigma(system, obs):
    """The scoring proxy scale: std of each observable over every real run (data/runs; as recipes.system_data)."""
    import l2v1
    runs = l2v1.load_runs(system)
    return {o: float(np.std(np.concatenate([r["y"][o] for r in runs]))) for o in obs}


def drift_sigma(system, model, metrics):
    """Per-observable scale for the late-drift flag and where it came from. Never a silent 1.0: that fallback made
    every rung whose metrics.json has no per-observable sigma_proxy (all but l2v0) flag any drift above 0.5 raw units
    (e.g. reservoir st1 level, whose real scale is ~108)."""
    sig, src, score = {}, {}, None
    for o in model["obs"]:
        m = metrics.get(o)
        if model["obs"][o].get("sigma"):
            sig[o], src[o] = float(model["obs"][o]["sigma"]), "model"
        elif isinstance(m, dict) and m.get("sigma_proxy"):
            sig[o], src[o] = float(m["sigma_proxy"]), "metrics"
        else:
            score = score or score_sigma(system, list(model["obs"]))
            if not score[o] > 0:
                raise SystemExit(f"{system}/{o}: no positive scale for the late-drift flag")
            sig[o], src[o] = score[o], "score_sigma"
    return sig, src


def run(system, meta, model, metrics, seed=11):
    rng = np.random.default_rng(seed)
    scheds = [(k, category_mimic(meta, k, 4000, rng)) for k in ("sustained", "order", "recovery", "composition") for _ in range(10)]
    controls = list(meta["bounds"])
    for _ in range(8):
        corner = {c: meta["bounds"][c][int(rng.integers(0, 2))] for c in controls}
        scheds.append(("corner_hold", [act(meta, **corner)] * 4000))
    sigma, sigma_source = drift_sigma(system, model, metrics)
    flags = {"nonfinite": 0, "late_drift": [], "clip_rate": {}, "sigma_source": sigma_source}
    t0 = time.monotonic()
    clip_hits = {o: 0 for o in model["obs"]}
    total = 0
    for kind, s in scheds:
        pred = L2.forecast(model, s)
        total += 4000
        for o, y in pred.items():
            if not np.all(np.isfinite(y)):
                flags["nonfinite"] += 1
            m = model["obs"][o]
            soft_lo = m["lo"] > 0.0
            soft_hi = not (o in ("renewable_share", "win_rate", "quality") and m["hi"] >= 1.0)
            clip_hits[o] += int(((np.abs(y - m["lo"]) < 1e-12) & soft_lo).sum() + ((np.abs(y - m["hi"]) < 1e-12) & soft_hi).sum())
            if kind == "corner_hold":
                d = abs(y[3500:].mean() - y[1500:2000].mean())
                if d > 0.5 * sigma[o]:
                    flags["late_drift"].append(o)
    elapsed = time.monotonic() - t0
    flags["clip_rate"] = {o: round(v / total, 4) for o, v in clip_hits.items()}
    flags["late_drift"] = sorted(set(flags["late_drift"]))
    flags["projected_40_s"] = round(elapsed / len(scheds) * 40, 2)
    return flags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="l2v0")
    ap.add_argument("--runtime", default="l2_predict.py")
    ap.add_argument("--systems", help="comma-separated subset (default: all 10); results merge into the stress file")
    ap.add_argument("--out", help="write the stress file here instead of models/<version>_stress.json")
    args = ap.parse_args()
    load_runtime(args.runtime)
    meta = load()
    path = Path(args.out) if args.out else ROOT / "models" / f"{args.version}_stress.json"
    out = json.loads(path.read_text()) if args.systems and path.exists() else {}
    for s in (args.systems.split(",") if args.systems else SYSTEMS):
        d = ROOT / "models" / s / args.version
        model = json.loads((d / "model.json").read_text())
        metrics = json.loads((d / "metrics.json").read_text())
        f = run(s, meta[s], model, metrics)
        out[s] = f
        worst = max(f["clip_rate"].items(), key=lambda kv: kv[1])
        print(f"{s:17s} nonfinite={f['nonfinite']} late_drift={f['late_drift'] or 'none'} "
              f"max_clip_rate={worst[0]}:{worst[1]:.1%} projected_40={f['projected_40_s']}s")
    path.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
