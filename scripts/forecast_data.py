"""Load real simulator readings and the forecasts that were committed BEFORE those readings existed.

The raw simulator logs are not published (see docs/DATA.md). Point GT_DATA_DIR (or --data) at a
private copy of the original `data/` directory to regenerate the forecast figures.

Two kinds of held-out forecast are in this repository:

* Pre-registered L2 v0 forecasts of each system's 1,150-step long run (E103L):
  systems/<sys>/experiments/E103_pred_L.npz, committed 2026-09-24 10:21 (c6c3eba); the long runs
  started 10:25-10:33. L2 v0 was fit only on the 280-350-step pilot (P1).
* Sealed forecasts of the W1 continuation (t = 1151 onward) from the best public models of
  2026-09-26: approvals/2026-09-26_wave1/<sys>/forecast.json, committed 05:53 (aa898ff); the W1
  steps ran 11:09-11:12. Those models were fit on data/runs only (t <= 1150).

Scores use the competition formula 1 / (1 + |error| / sigma) against NOISY readings with a proxy
sigma (std of the observable over the pilot run, as in src/compare.py). The organizer's sigma is
fixed and undisclosed, so these numbers are comparable with each other, not with the leaderboard.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SYSTEMS = ["ad_auction", "epidemic", "hospital_queue", "market", "power_grid", "reservoir",
           "social_contagion", "supply_chain", "traffic", "wildlife"]
META = json.loads((ROOT / "static" / "kit_meta.json").read_text())


def data_dir(arg: str | None = None) -> Path:
    d = Path(arg or os.environ.get("GT_DATA_DIR", ROOT / "data"))
    if not (d / "runs").is_dir():
        raise SystemExit(f"no simulator logs at {d} (set GT_DATA_DIR to a private copy of data/; see docs/DATA.md)")
    return d


def _jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def readings(path: Path, observables):
    """Header + per-step noisy readings of one run file; reading t is the state after action t."""
    rows = _jsonl(path)
    header = next(r for r in rows if r.get("kind") == "header" or "actions" in r)
    oks = sorted((r for r in rows if r.get("kind") == "ok"), key=lambda r: r["t"])
    t = np.array([r["t"] for r in oks])
    y = {o: np.array([float(r["observation"][o]) for r in oks]) for o in observables}
    return header, t, y


def sigma_proxy(system):
    m = json.loads((ROOT / "models" / system / "l2v0" / "metrics.json").read_text())
    return {o: float(m[o]["sigma_proxy"]) for o in META[system]["observables"]}


def tick_score(pred, truth, sigma):
    return 1.0 / (1.0 + np.abs(pred - truth) / sigma)


def long_run(system, data: Path):
    """E103L: observed readings, the pre-registered L2 v0 forecast, and persistence."""
    obs = META[system]["observables"]
    spec = json.loads((ROOT / "systems" / system / "experiments" / "E103.json").read_text())
    run = spec["runs"]["L"]
    header, t, y = readings(data / "runs" / system / f"{run['run_id']}.jsonl", obs)
    pred = dict(np.load(ROOT / "systems" / system / "experiments" / "E103_pred_L.npz"))
    n = len(t)
    init = run["initial"]
    return {
        "t": t, "y": y, "initial": init, "run_id": run["run_id"],
        "pred": {o: np.asarray(pred[o], dtype=float)[:n] for o in obs},
        "persist": {o: np.full(n, float(init[o])) for o in obs},
        "sections": spec.get("sections") or [],
    }


def w1_segment(system, data: Path):
    """W1 continuation of E103L: observed readings vs the sealed best-public forecast."""
    obs = META[system]["observables"]
    lr = long_run(system, data)
    seg_path = next((data / "reserve" / system).glob(f"{lr['run_id']}.W1-*.jsonl"))
    _, t, y = readings(seg_path, obs)
    sealed = json.loads((ROOT / "approvals" / "2026-09-26_wave1" / system / "forecast.json").read_text())
    name = next(k for k in sealed["models"] if "best_public" in k)
    rows = sealed["models"][name]["rows"]
    t_first = int(sealed["t_first"])
    idx = t - t_first
    keep = (idx >= 0) & (idx < len(next(iter(rows.values()))))
    return {
        "t": t[keep], "y": {o: y[o][keep] for o in obs}, "model": name,
        "pred": {o: np.asarray(rows[o], dtype=float)[idx[keep]] for o in obs},
        "persist": {o: np.full(int(keep.sum()), float(lr["initial"][o])) for o in obs},
        "history": lr,
    }


def mean_score(pred, truth, sigma, observables):
    return float(np.mean([tick_score(pred[o], truth[o], sigma[o]).mean() for o in observables]))
