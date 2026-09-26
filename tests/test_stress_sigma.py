"""The stress late-drift flag uses a real per-observable scale, never a silent 1.0.

  .venv/bin/python tests/test_stress_sigma.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import l2v1  # noqa: E402
import stress  # noqa: E402


def load(system, version):
    d = ROOT / "models" / system / version
    return json.loads((d / "model.json").read_text()), json.loads((d / "metrics.json").read_text())


def main():
    # an L2-rooted structure rung: no model sigma, no per-observable sigma_proxy -> the scoring scale
    model, metrics = load("reservoir", "st1")
    sig, src = stress.drift_sigma("reservoir", model, metrics)
    runs = l2v1.load_runs("reservoir")
    for o in model["obs"]:
        assert src[o] == "score_sigma" and sig[o] != 1.0
        assert sig[o] == float(np.std(np.concatenate([r["y"][o] for r in runs]))), o
    assert sig["level"] > 50
    print(f"ok  reservoir st1: scoring scale {({o: round(v, 4) for o, v in sig.items()})}")

    # l2v0 keeps its metrics sigma_proxy (the flag's behaviour there is unchanged)
    model, metrics = load("reservoir", "l2v0")
    sig, src = stress.drift_sigma("reservoir", model, metrics)
    assert all(src[o] == "metrics" and sig[o] == metrics[o]["sigma_proxy"] for o in model["obs"])
    print("ok  reservoir l2v0: metrics sigma_proxy")

    # an L1-rooted rung carries its own sigma
    model, metrics = load("epidemic", "st3")
    sig, src = stress.drift_sigma("epidemic", model, metrics)
    assert all(src[o] == "model" and sig[o] == model["obs"][o]["sigma"] for o in model["obs"])
    print("ok  epidemic st3: model sigma")
    print("ALL STRESS SIGMA TESTS PASSED")


if __name__ == "__main__":
    main()
