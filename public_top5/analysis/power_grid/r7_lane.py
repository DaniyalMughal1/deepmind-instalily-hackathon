"""R7/R8 power_grid lane harness (PUBLIC_TOP5_PUSH): in-memory variants of the R6 public-max model, local all/late
scores, and exposure (bite) under the inferred public schedule families (public_top5/tools/pubsched.py).

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r7_lane.py [--episodes 24]
"""
import argparse
import copy
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402

BASE = ROOT / "models/release/top5/R6/power_grid"


def load_mod(folder, name):
    spec = importlib.util.spec_from_file_location(name, str(Path(folder) / "predict.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = load_mod(BASE, "pg_r6_base")
M0 = json.loads((BASE / "model.json").read_text())


def variant(edit=None):
    m = copy.deepcopy(M0)
    if edit:
        edit(m)
    return m


def run_model(m, actions, initial, mod=None):
    mod = mod or MOD
    with np.errstate(all="ignore"):
        out = mod.forecast(m, list(actions), dict(initial))
    return {k: np.asarray(v, float) for k, v in out.items()}


def local_scores(models, late=1150, runs=None):
    runs = runs or le.load_runs("power_grid")
    sig = le.sigmas(runs)
    res = {}
    for name, (m, mod) in models.items():
        S = {o: [] for o in sig}
        L = []
        for r in runs:
            p = run_model(m, r["actions"], r["initial"], mod)
            ok = ~np.isnan(r["y"]["load"])
            for o in sig:
                S[o].append((1 / (1 + np.abs(p[o] - r["y"][o]) / sig[o]))[ok])
            L.append((r["t"] > late)[ok])
        L = np.concatenate(L)
        row = {}
        for o in sig:
            s = np.concatenate(S[o])
            row[o] = (float(s.mean()), float(s[L].mean()))
        row["mean"] = (float(np.mean([row[o][0] for o in sig])), float(np.mean([row[o][1] for o in sig])))
        res[name] = row
    return res, sig


def exposure(mb, mv, fam, episodes, sig, seed=11, modb=None, modv=None):
    meta = json.loads((ROOT / "static/kit_meta.json").read_text())["power_grid"]
    census = json.loads((ROOT / "static/census_summary.json").read_text())["power_grid"]["stats"]
    gen = ps.FAMILIES[fam]
    rng = np.random.default_rng(seed)
    bite, frac = [], []
    for _ in range(episodes):
        init = {k: float(rng.uniform(census[k]["quantiles"]["min"], census[k]["quantiles"]["max"])) for k in meta["observables"]}
        acts = gen(meta, 4000, rng)
        pb, pv = run_model(mb, acts, init, modb), run_model(mv, acts, init, modv)
        b = np.mean([np.minimum(np.abs(pv[o] - pb[o]) / sig[o], 1.0) for o in sig], axis=0)
        bite.append(b.mean())
        frac.append(np.mean(b > 1e-9))
    return float(np.mean(bite)), float(np.mean(frac))
