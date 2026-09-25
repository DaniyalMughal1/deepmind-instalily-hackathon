"""4,000-step stress suite for a fitted L2 model (no ground truth needed; plan §7).

  .venv/bin/python src/stress.py --version l2v0
Per system: 10 schedules per category generator + up to 8 constant corner holds, 4,000 steps each.
Flags (prompts to inspect, not automatic rejections):
  nonfinite   any non-finite forecast
  clip_rate   share of forecasts sitting on the soft envelope (lo/hi) -- hard physical bounds excluded
  late_drift  constant corner holds: |mean(3500:4000) - mean(1500:2000)| > 0.5 sigma_proxy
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


def run(system, meta, model, metrics, seed=11):
    rng = np.random.default_rng(seed)
    scheds = [(k, category_mimic(meta, k, 4000, rng)) for k in ("sustained", "order", "recovery", "composition") for _ in range(10)]
    controls = list(meta["bounds"])
    for _ in range(8):
        corner = {c: meta["bounds"][c][int(rng.integers(0, 2))] for c in controls}
        scheds.append(("corner_hold", [act(meta, **corner)] * 4000))
    flags = {"nonfinite": 0, "late_drift": [], "clip_rate": {}}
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
                sig = model["obs"][o].get("sigma") or metrics.get(o, {}).get("sigma_proxy", 1.0)
                if d > 0.5 * sig:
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
    args = ap.parse_args()
    load_runtime(args.runtime)
    meta = load()
    path = ROOT / "models" / f"{args.version}_stress.json"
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
