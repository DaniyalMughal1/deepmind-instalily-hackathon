"""Model recipes that can be refitted on any training fold (used by the recalibrated promotion gate).

A recipe has .fit(sd, train) -> predictor, where train is a list of (run, row_mask | None) and
predictor(run) -> {observable: array}. Clip ranges, ridge fits and output envelopes use training rows only.
  L2Recipe(spec)      per-control ("pc") or corridor ("corr") filter bank with a fixed per-observable config
  FixedRecipe(model)  an already-fitted model.json (e.g. the pilot-only L2 v0 that was uploaded); never refitted
  PersistenceRecipe   the noisy initial reading held flat
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2v1 as V  # noqa: E402
from kitmeta import ROOT  # noqa: E402

RT = V.RT
SLOW_TAUS = (300.0, 1000.0)


def system_data(system, meta, census):
    runs = V.load_runs(system)
    long = next(r for r in runs if r["tag"].startswith("E103"))
    short = [r for r in runs if r is not long]
    spec = json.loads((ROOT / "systems" / system / "experiments" / "E103.json").read_text())
    secs, a = [], 0
    for s in spec["sections"]:
        secs.append((s["name"], a, a + s["length"]))
        a += s["length"]
    obs = meta["observables"]
    return {"system": system, "meta": meta, "runs": runs, "long": long, "short": short, "obs": obs,
            "census": census[system], "base": V.base_model(system, meta, census), "period": V.PERIOD.get(system),
            "sections": secs, "Hmax": max(len(r["actions"]) for r in short),
            "sigma": {o: float(np.std(np.concatenate([r["y"][o] for r in runs]))) or 1.0 for o in obs}}


def step_scores(sd, pred, run):
    """Per-step score (mean over observables of 1/(1+|e|/sigma))."""
    return np.mean([1.0 / (1.0 + np.abs(pred[o] - run["y"][o]) / sd["sigma"][o]) for o in sd["obs"]], axis=0)


def envelope(o, y):
    rng = float(y.max() - y.min())
    hi = float(y.max()) + 0.5 * rng
    return max(0.0, float(y.min()) - 0.5 * rng), (min(hi, 1.0) if o in V.RATIO_OBS else hi)


# ------------------------------------------------------------------ L2 filter banks
def _lam(sd, run):
    m = sd["meta"]
    return RT.corridor_coordinate(run["actions"], m["controls"], m["r"], m["p"])


def raw_design(arch, sd, run):
    if arch == "pc":
        return V.design_v1(sd["base"], run)[1]
    return RT.features(_lam(sd, run), sd["period"])[1]


def design(arch, sd, run, clip):
    if arch == "pc":
        return V.design_v1(sd["base"], run, clip=clip)[0]
    return RT.features(_lam(sd, run), sd["period"], clip)[0]


def pc_blocks(sd, width):
    m = len(sd["base"]["controls"])
    sizes = (("filt", m * len(RT.V1_TAUS)), ("dfilt", m * len(RT.V1_DTAUS)),
             ("pairs", len(RT.V1_PAIR_TAUS) * (m * (m - 1) // 2)), ("reset", len(RT.RESET_TAUS)),
             ("y0", len(sd["base"]["y0_obs"]) * (len(RT.V1_Y0_TAUS) + 1)))
    idx, start = {}, 0
    for name, n in sizes:
        idx[name] = list(range(start, start + n))
        start += n
    idx["period"] = list(range(start, width))
    k = len(RT.V1_TAUS)
    idx["filt_slow"] = [j * k + RT.V1_TAUS.index(t) for j in range(m) for t in SLOW_TAUS]
    return idx


def rec_cols(spec, sd, o, width):
    c = spec["cfg"][o]
    mult = spec.get("alpha_mult", 1.0)
    if spec["arch"] == "pc":
        y0, n_pc, alpha = c
        y0 = y0 and not spec.get("no_y0")
        n_pc = 0 if spec.get("no_pcq") else n_pc
        idx = pc_blocks(sd, width)
        blocks = ["filt", "reset", "period"] if spec.get("filters_only") else ["filt", "dfilt", "pairs", "reset", "period"]
        if y0:
            blocks.append("y0")
        cols = {i for b in blocks for i in idx[b]}
        if spec.get("no_slow"):
            cols -= set(idx["filt_slow"])
        return sorted(cols), n_pc, alpha * mult
    var, alpha = c
    n_lin0 = len(RT.FILTER_TAUS) + len(RT.RESET_TAUS) + (4 if sd["period"] else 0)
    return (list(range(n_lin0)) if var == "lin" else list(range(width))), 0, alpha * mult


class L2Recipe:
    def __init__(self, spec, name="l2"):
        self.spec, self.name = spec, name

    def fit(self, sd, train):
        arch = self.spec["arch"]
        rows = [np.ones(len(r["actions"]), bool) if m is None else m for r, m in train]
        R = np.vstack([raw_design(arch, sd, r)[k] for (r, _), k in zip(train, rows)])
        clip = (R.min(axis=0), R.max(axis=0))
        X = np.vstack([design(arch, sd, r, clip)[k] for (r, _), k in zip(train, rows)])
        fits = {}
        for o in sd["obs"]:
            y = np.concatenate([r["y"][o][k] for (r, _), k in zip(train, rows)])
            cols, n_pc, alpha = rec_cols(self.spec, sd, o, X.shape[1])
            fits[o] = (cols, V.ridge(X[:, cols], y, alpha, n_pc), *envelope(o, y))

        def predict(run):
            Xr = design(arch, sd, run, clip)
            return {o: np.clip(V.ridge_apply(f, Xr[:, cols]), lo, hi) for o, (cols, f, lo, hi) in fits.items()}
        return predict


class FixedRecipe:
    def __init__(self, model, name="fixed"):
        self.model, self.name = model, name
        self.needs_pilot = True      # pilot-only models: skip folds that hold the pilot out

    def fit(self, sd, train):
        return lambda run: RT.forecast(self.model, run["actions"], run["initial"])


class PersistenceRecipe:
    name = "persistence"

    def fit(self, sd, train):
        return lambda run: {o: np.full(len(run["actions"]), float(run["initial"][o])) for o in sd["obs"]}


def spec_from_model(m):
    if m.get("mode") == "per_control":
        return {"arch": "pc", "cfg": {o: (bool(v["y0"]), V.N_PC if v["pca"] is not None else 0, v["alpha"])
                                      for o, v in m["obs"].items()}}
    return {"arch": "corr", "cfg": {o: (v["variant"], v["alpha"]) for o, v in m["obs"].items()}}


def exported_spec(system, version="l2v1"):
    return spec_from_model(json.loads((ROOT / "models" / system / version / "model.json").read_text()))


def best_known_recipe(system):
    """The recipe behind the best public score so far, read from the hash-verified models/release/best_public copy."""
    reg = json.loads((ROOT / "models" / "best_known.json").read_text())[system]
    v = reg["best_version"]
    m = json.loads((ROOT / "models" / "release" / "best_public" / system / "model.json").read_text()) \
        if v != "T3 persistence" else None
    if v == "l2v0":      # uploaded v0 = pilot-only corridor fit; its recipe never sees more data
        return FixedRecipe(m, f"{system}:best:l2v0")
    if v == "l2v1":
        return L2Recipe(spec_from_model(m), f"{system}:best:l2v1")
    if v.startswith("l1"):
        from l1 import L1Recipe      # lazy: l1 imports this module
        return L1Recipe(m["config"], f"{system}:best:{v}")
    if v.startswith("st"):
        from structure import best_recipe      # lazy: structure imports this module
        return best_recipe(system, m, f"{system}:best:{v}")
    if v == "T3 persistence":
        return PersistenceRecipe()
    raise ValueError(f"{system}: no recipe for best-known version {v!r}")
