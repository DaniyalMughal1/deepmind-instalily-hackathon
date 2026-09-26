"""The Wave-1 reserve data version (data/reserve/), read-only: the E103L long-run extensions of 2026-09-26.

The v1 loaders (l2v1.load_runs, recipes.system_data) read data/runs/ only, so the section-7 gate never sees these rows:
they are E103L's continuation (t >= 1151), i.e. the future of every S2 fold and part of the S1 held-out run. Round 6 uses
them only (a) in the deployment fit of the round's one new or refitted layer (every other layer and the root stay frozen
at their best-public parameters) and (b) as a late-horizon check. Same code as Shadow structure/r6/sat/w1data.py.
"""
from pathlib import Path

import numpy as np

from gw import DATA, read_jsonl

RESERVE = DATA / "reserve"


def load_w1(system):
    """The Wave-1 extension segment: {'actions', 'y', 't', 'parent_run_id', 'design_id', 'start_t'}."""
    files = sorted((RESERVE / system).glob("*.W1-*.jsonl"))
    assert len(files) == 1, (system, files)
    log = read_jsonl(files[0])
    heads = [r for r in log if r["kind"] == "header"]
    assert len(heads) == 1 and heads[0]["parent_exp_id"] == "E103L", files[0]
    h = heads[0]
    oks = sorted((r for r in log if r["kind"] == "ok"), key=lambda r: r["t"])
    t = np.array([r["t"] for r in oks])
    assert t[0] == h["start_t"] == 1151 and np.all(np.diff(t) == 1) and len(oks) == len(h["actions"]), system
    obs = list(oks[0]["observation"])
    y = {o: np.array([float(r["observation"][o]) for r in oks]) for o in obs}
    assert all(np.all(np.isfinite(v)) for v in y.values()), system
    return {"actions": h["actions"], "y": y, "t": t, "parent_run_id": h["run_id"], "design_id": h["design_id"],
            "start_t": h["start_t"]}


def extended_long(sd):
    """E103L + its W1 continuation as one run dict (same keys as sd['long']); 'n_base' = E103L length (1150)."""
    L, w = sd["long"], load_w1(sd["system"])
    n = len(L["actions"])
    assert n == w["start_t"] - 1, (n, w["start_t"])
    return {"tag": L["tag"] + "+W1", "actions": list(L["actions"]) + list(w["actions"]), "initial": L["initial"],
            "y": {o: np.concatenate([L["y"][o], w["y"][o]]) for o in L["y"]}, "n_base": n}


def deploy_train(sd):
    """Deployment training set with W1: the short runs in data/runs order, then E103L extended with its W1 rows (the
    order of the Shadow lanes' deploy fits, so the deployed blocks are byte-identical)."""
    return [(r, None) for r in sd["short"]] + [(extended_long(sd), None)]
