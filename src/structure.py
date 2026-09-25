"""Structure add-ons (plan §6, rung st1): mechanism layers on top of the best-public model, gated by src/gate.py.

  .venv/bin/python src/structure.py                    # reservoir, market, ad_auction -> models/<sys>/st1/,
                                                       #   models/release/st1/<sys>/, models/st1_summary.json
  .venv/bin/python src/structure.py --systems reservoir
Selection (2026-09-25, at most 3 systems): Shadow structure review over all 10 systems (system-scientist memos,
adversarial searches, tournaments), each record adversarially verified, then a 3-judge panel; all three judges chose
reservoir, market and ad_auction. The layers (runtime/l2st_predict.py, runtime/l1st_predict.py):
  reservoir   on the best-public l2v0: inflow = reset-locked river clock (period fitted), level = leaky volume balance
              with bank storage and a spill cap, outflow = min(request, capacity(level)) + spill; quality = l2v0
  market      on the best-public l2v0: depth = first-order stock toward a static tax/interest target + reset bump;
              price and volume = l2v0
  ad_auction  on the best-public L1: spend <= budget_cap, bid == 0 -> win_rate = spend = 0 (parameter-free);
              conversions = L1
A layer replaces only the observables it names; all others are the best-public model's output, unchanged. Layer
parameters are fitted on the fold's training rows only, and every training/screen prediction goes through the deployed
runtime, so parity is by construction. The base is never refitted for deployment: the released folder is the
best-public model.json plus a "structure" block. Screen (unchanged §7): S1 out-of-run, S2 in-run, S3 alt seeds for the
stochastic L1 base (the l2v0 bases and the layer fits are deterministic).
"""
import argparse
import importlib.util
import json
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate  # noqa: E402
import ledger  # noqa: E402
from kitmeta import ROOT, load  # noqa: E402
from recipes import best_known_recipe, envelope, step_scores, system_data  # noqa: E402

VERSION = "st1"
SYSTEMS_ST = ("reservoir", "market", "ad_auction")


def _runtime(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "runtime" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RT_L2S = _runtime("l2st_predict")
RT_L1S = _runtime("l1st_predict")


def _meta_block(sd, controls):
    return {"bounds": {c: list(sd["meta"]["bounds"][c]) for c in controls}, "ref": {c: sd["meta"]["r"][c] for c in controls}}


def _rows(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else mask


# ------------------------------------------------------------------ reservoir: stock-flow identity layer
RES_T_MIN = 6                        # clock fit excludes the start-up transient (gone by t ~ 5)
RES_BOUNDS = ([0, 0, np.log(2), -400, 10, 0, 900], [0.01, 0.1, np.log(500), 400, 25, 3, 1000])
RES_STARTS = ([0.0012, 0.005, np.log(30), -100, 15.8, 0.8, 942], [0.0012, 0.003, np.log(60), 0, 15.8, 0.5, 945])


def _clock_design(t, P):
    return np.stack([np.ones_like(t), np.sin(2 * np.pi * t / P), np.cos(2 * np.pi * t / P)], 1)


def fit_reservoir(sd, train):
    st = {"kind": "reservoir_sf", **_meta_block(sd, ("release_rate", "irrigation_allocation"))}
    # 1. common-phase river clock on inflow, t = 1..n from reset (coarse period grid, then refine)
    T, Y = [], []
    for r, m in train:
        t = np.arange(1, len(r["actions"]) + 1, dtype=float)
        keep = _rows(r, m) & (t >= RES_T_MIN)
        T.append(t[keep])
        Y.append(np.asarray(r["y"]["inflow"])[keep])
    T, Y = np.concatenate(T), np.concatenate(Y)
    best = None
    for grid in (np.arange(55.0, 85.0, 0.01), None):
        if grid is None:
            grid = np.arange(best[1] - 0.02, best[1] + 0.02, 0.0005)
        for P in grid:
            X = _clock_design(T, P)
            b, *_ = np.linalg.lstsq(X, Y, rcond=None)
            rss = float(((Y - X @ b) ** 2).sum())
            if best is None or rss < best[0]:
                best = (rss, float(P), b)
    st["P"], st["b"] = best[1], best[2].tolist()
    # 2. start-up transient: excess_t = (a0 + a1 L0) 0.5^(t-1), t = 1..4
    Xr, yr = [], []
    for r, m in train:
        rows, L0 = _rows(r, m), float(r["initial"]["level"])
        for t in range(1, 5):
            if t <= len(rows) and rows[t - 1]:
                clock = float((_clock_design(np.array([float(t)]), st["P"]) @ best[2])[0])
                Xr.append([0.5 ** (t - 1), 0.5 ** (t - 1) * L0])
                yr.append(float(r["y"]["inflow"][t - 1]) - clock)
    st["a"] = np.linalg.lstsq(np.array(Xr), np.array(yr), rcond=None)[0].tolist()
    st["L0_default"] = float(np.median([float(r["initial"]["level"]) for r, _ in train]))
    # 3. volume balance + outlet saturation + spill: output-error least squares on level and outflow
    data = []
    for r, m in train:
        rows = _rows(r, m)
        last = int(np.nonzero(rows)[0].max()) + 1                      # masks are prefixes (FC) or all rows
        L0 = float(r["initial"]["level"])
        req = RT_L2S._control(st, r["actions"], "release_rate") + RT_L2S._control(st, r["actions"], "irrigation_allocation")
        data.append((req[:last], RT_L2S._clock(st, last, L0), L0, np.asarray(r["y"]["level"])[:last],
                     np.asarray(r["y"]["outflow"])[:last], rows[:last]))

    def unpack(p):
        return p[0], p[1], float(np.exp(p[2])), p[3], p[4], p[5], p[6]

    def resid(p):
        th, rr = unpack(p), []
        for req, inflow, L0, yl, yo, rows in data:
            level, outflow = RT_L2S._reservoir_path(*th, req, inflow, L0)
            rr += [((level - yl) / 4.0)[rows], ((outflow - yo) / 0.05)[rows]]
        return np.concatenate(rr)

    fit = min((least_squares(resid, s, method="trf", max_nfev=400, bounds=RES_BOUNDS) for s in RES_STARTS),
              key=lambda s: s.cost)
    for key, v in zip(("c", "k", "tauG", "goff", "cap0", "cap1", "Lcap"), unpack(fit.x)):
        st[key] = float(v)
    return st


# ------------------------------------------------------------------ market: depth stock law
DEPTH_FIT_T0 = 40                    # law fitted on t >= 40 (the reset bump is fitted separately on t < 40)
TAX_P, IR_P = 0.05, 0.1


def _depth_inputs(st, run):
    return RT_L2S._control(st, run["actions"], "interest_rate"), RT_L2S._control(st, run["actions"], "transaction_tax")


def _depth_law(st, run):
    ir, tax = _depth_inputs(st, run)
    return RT_L2S._depth_path(st["a"], RT_L2S._depth_target(st, ir, tax), float(run["initial"]["depth"]))


def fit_market(sd, train):
    st = {"kind": "market_depth", "tax_p": TAX_P, "ir_p": IR_P, **_meta_block(sd, ("interest_rate", "transaction_tax"))}
    data, levels = [], set()
    for r, m in train:
        rows = _rows(r, m) & (np.arange(len(r["actions"])) >= DEPTH_FIT_T0)
        if rows.any():
            data.append((r, np.asarray(r["y"]["depth"]), rows))
            levels |= set(np.round(_depth_inputs(st, r)[1][rows], 4).tolist())
    fit_k = len(levels) >= 3                # pre-declared: the tax exponent needs >= 3 distinct tax levels, else k = 1

    def params(x):
        return {"a": x[0], "T0": x[1], "B": x[2], "c_ir": x[3], "k": x[4] if fit_k else 1.0}

    def resid(x):
        s = {**st, **params(x)}
        return np.concatenate([(_depth_law(s, r) - y)[rows] for r, y, rows in data])

    best = None
    for a0 in (0.80, 0.87, 0.93):
        for k0 in ((0.5, 1.0, 2.0) if fit_k else (None,)):
            x0 = [a0, 90.0, 48.0, 0.0] + ([k0] if fit_k else [])
            lo = [0.0, 0.0, -200.0, -100.0] + ([0.2] if fit_k else [])
            hi = [0.995, 200.0, 200.0, 100.0] + ([3.0] if fit_k else [])
            s = least_squares(resid, x0, bounds=(lo, hi))
            if best is None or s.cost < best.cost:
                best = s
    st.update({k: float(v) for k, v in params(best.x).items()})
    st["lo"], st["hi"] = envelope("depth", np.concatenate([np.asarray(r["y"]["depth"])[_rows(r, m)] for r, m in train]))
    # reset bump (Erlang-2 in s = t + 1) on the law residuals at t < 40
    E = []
    for r, m in train:
        rows = _rows(r, m)[:DEPTH_FIT_T0]
        e = (np.asarray(r["y"]["depth"]) - _depth_law(st, r))[:DEPTH_FIT_T0]
        E.append((e, rows))

    def bump_resid(p):
        return np.concatenate([(RT_L2S._depth_bump(p[0], p[1], len(e)) - e)[rows] for e, rows in E])

    g = least_squares(bump_resid, [11.0, 8.0], bounds=([-50.0, 1.0], [50.0, 60.0])).x
    st["bump_g"], st["bump_tau"] = float(g[0]), float(g[1])
    return st


# ------------------------------------------------------------------ ad_auction: auction identities (no parameters)
def fit_ad_auction(sd, train):
    return {"kind": "auction_capkill", **_meta_block(sd, ("bid", "budget_cap"))}


LAYER_FIT = {"reservoir": fit_reservoir, "market": fit_market, "ad_auction": fit_ad_auction}


# ------------------------------------------------------------------ recipes
class LayerRecipe:
    """Best-public base + structure layer. base: a fixed model dict (uploaded l2v0, never refitted) or an L1Recipe
    (refitted per fold with its own seeds, exactly as the best-known L1 recipe)."""

    def __init__(self, system, base, name):
        self.system, self.base, self.name = system, base, name
        self.fixed = isinstance(base, dict)

    def base_model(self, sd, train):
        if self.fixed:
            return self.base
        self.base.fit(sd, train)                                   # memoized L1 fit; same key as L1Recipe.fit
        return self.base._memo[tuple((r["tag"], -1 if m is None else int(m.sum())) for r, m in train)]

    def fit(self, sd, train):
        model = {**self.base_model(sd, train), "structure": LAYER_FIT[self.system](sd, train)}
        rt = RT_L2S if self.fixed else RT_L1S
        return lambda run: rt.forecast(model, run["actions"], run["initial"])


def best_recipe(system, model, name):
    """Recipe behind a released st1 model (used by recipes.best_known_recipe once st1 is best-known)."""
    base = {k: v for k, v in model.items() if k not in ("structure", "base_version")}
    base["version"] = model["base_version"]
    if model["base_version"].startswith("l1"):
        from l1 import L1Recipe      # lazy: l1 imports recipes
        base = L1Recipe(model["config"])
    return LayerRecipe(system, base, name)


# ------------------------------------------------------------------ per system
def hol_detail(sd, recipe):
    pred = recipe.fit(sd, [(r, None) for r in sd["short"]])(sd["long"])
    w, _ = gate.hol_weights(sd)
    L = sd["long"]
    per_obs = {o: float((w * (1.0 / (1.0 + np.abs(pred[o] - L["y"][o]) / sd["sigma"][o]))).sum()) for o in sd["obs"]}
    cats = {}
    for name, a, b in sd["sections"]:
        c = gate.CATEGORY[name]
        m = np.zeros(len(w), bool)
        m[a:b] = True
        cats.setdefault(c, np.zeros(len(w), bool))
        cats[c] |= m & (w > 0)
    s = step_scores(sd, pred, L)
    return per_obs, {c: float(s[m].mean()) for c, m in cats.items() if m.any()}


def run_system(system):
    from l1 import ALT_SEEDS, L1Recipe      # lazy: l1 imports recipes
    meta = load()[system]
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    sd = system_data(system, meta, census)
    reg = json.loads((ROOT / "models" / "best_known.json").read_text())[system]
    base_model = json.loads((ROOT / "models" / "release" / "best_public" / system / "model.json").read_text())
    inc = best_known_recipe(system)
    if reg["best_version"] == "l2v0":
        cand, alt, rt = LayerRecipe(system, base_model, f"{system}:{VERSION}"), None, "l2st_predict.py"
    elif reg["best_version"].startswith("l1"):
        cand = LayerRecipe(system, inc, f"{system}:{VERSION}")               # shares the incumbent's L1 fits
        alt = LayerRecipe(system, L1Recipe(base_model["config"], seeds=ALT_SEEDS), f"{system}:{VERSION}:alt")
        rt = "l1st_predict.py"
    else:
        raise ValueError(f"{system}: no structure layer for best-known version {reg['best_version']!r}")
    rec = gate.judge(sd, cand, inc, cand_alt=alt)
    obs_c, cat_c = hol_detail(sd, cand)
    obs_i, cat_i = hol_detail(sd, inc)
    layer = LAYER_FIT[system](sd, [(r, None) for r in sd["runs"]])
    final = {**base_model, "version": VERSION, "base_version": reg["best_version"], "structure": layer}
    d = ROOT / "models" / system / VERSION
    d.mkdir(parents=True, exist_ok=True)
    (d / "model.json").write_text(json.dumps(final))
    shutil.copy(ROOT / "runtime" / rt, d / "predict.py")
    metrics = {"base": f"best_public {reg['best_version']} ({reg['best_zip']})", "incumbent": inc.name, "screen": rec,
               "hol_by_observable": {"candidate": obs_c, "incumbent": obs_i},
               "hol_by_category": {"candidate": cat_c, "incumbent": cat_i}, "layer": layer}
    (d / "metrics.json").write_text(json.dumps(metrics, indent=1))
    rd = ROOT / "models" / "release" / VERSION / system
    if rd.exists():
        ledger.guard_release_dir(rd)
        shutil.rmtree(rd)
    shutil.copytree(d, rd, ignore=shutil.ignore_patterns("metrics.json"))
    return system, metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", default=",".join(SYSTEMS_ST))
    ap.add_argument("--procs", type=int, default=3)
    args = ap.parse_args()
    systems = [s for s in args.systems.split(",") if s]
    with Pool(min(args.procs, len(systems))) as pool:
        results = dict(pool.map(run_system, systems))
    path = ROOT / "models" / f"{VERSION}_summary.json"
    summary = json.loads(path.read_text()) if path.exists() else {}
    summary.update(results)
    path.write_text(json.dumps(summary, indent=1))
    print(f"{'system':12s} {'S1 HOL':>8s} {'S2 FC':>8s} {'S3 alt':>8s}  screen")
    for s, m in results.items():
        r = m["screen"]
        s3 = f"{r['gain_hol_alt_seeds']:+.4f}" if "gain_hol_alt_seeds" in r else "     n/a"
        print(f"{s:12s} {r['gain_hol']:+.4f} {r['gain_fc']:+.4f} {s3}  {'PASS' if r['screen_pass'] else 'FAIL ' + '; '.join(r['fails'])}")


if __name__ == "__main__":
    main()
