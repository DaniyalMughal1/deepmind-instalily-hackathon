"""Structure add-ons (plan §6, rungs st1-st6): mechanism layers on top of the best-public model, gated by src/gate.py.

Round 6 Saturday (st6, ST6 below): after the Wave-1 long-run extensions (data/reserve/), eight Shadow lanes each
pre-registered one change per system before any gate score (Shadow structure/r6/sat/, tag r6sat-protocol-2026-09-26),
then an independent verifier re-ran every gate-passer. Only market qualified: market_price_desat, Round 5 lane A's
kinked on-corridor price-level law, with the Wave-1 lambda-0.25 hold added to its deployment slope fit
(src/reserve_data.py; gate folds never see Wave-1 rows). It replaces price only; volume and depth stay st2.

Round 6 (st5, ST5 below): at the user's direction, a Friday slot-harvest audit of already-built zero-credit candidates
(no new mechanism search). power_grid thermostatic-load (TCL) population (Round 4 scout, pre-declared, gated then
against the same st2 incumbent) replaces load only; frequency and renewable_share stay the best-public output.

Round 5 (st4, ST4 below): at the user's direction, a zero-credit search on the four lowest best-public systems
(wildlife, hospital_queue, market, traffic) plus a strict independent-correction scout for social_contagion. Each layer
is appended to the current best-public chain and replaces one failing observable, only in the regime where its law is
verified: traffic admitted-demand flow on settled unsaturated loaded holds (flow = ramp x D(toll); both flows),
hospital_queue mass-balance drain at the reference action r after an overload (queue), wildlife restart of the l2v0 prey
memory after a verified exact-r equilibrium (both prey). Market and social_contagion: no candidate.

Round 4 (st3, ST3 below): at the user's direction, a targeted search for epidemic and social_contagion (the two lowest
best-public systems) plus strictly new mechanisms elsewhere. Mechanistic submodels may replace a failing observable
outright (as the reservoir st1 layer did), with the best-public output kept as the runtime fallback: epidemic SEIRS with
waning and importation plus the bed stock-flow identity (both observables), social_contagion adoption compartments per
community (both observables), ad_auction audience-reach depletion stock (spend, chained after the st1 identities).
Layer fits are multi-start nonlinear least squares: run this rung under the pinned numpy 2.3.5 / scipy 1.16.3.

Round 3 (st2, ST2 below): at the user's direction, beyond the plan's original three-system structure phase. One
verified layer per system on the current best-public model (market chains it after its st1 depth layer): traffic
drain gate, power_grid renewable plateau, market traded-volume stock, hospital_queue mass-balance envelope,
supply_chain order-0 identities, wildlife r-hold prey equilibrium. Layer code: src/layers/*.py (verbatim from the
verified Shadow builds); the runtimes embed their apply-side code verbatim. Same screen, same parity-by-construction.

Round 2 (st1):

  <pinned py3.12> src/structure.py                     # default --version st6 -> models/<sys>/st6/,
                                                       #   models/release/st6/<sys>/, models/st6_summary.json
  .venv/bin/python src/structure.py --version st1 --systems reservoir     # Round 2 (st1; needs a pre-st1 best-public)
  .venv/bin/python src/structure.py --version st2                         # Round 3 (st2) layer chains, see ST2
  <pinned py3.12> src/structure.py --version st3                          # Round 4 (st3) layer chains, see ST3
  <pinned py3.12> src/structure.py --version st4                          # Round 5 (st4) layer chains, see ST4
  <pinned py3.12> src/structure.py --version st5                          # Round 6 (st5) layer chains, see ST5
  <pinned py3.12> src/structure.py --version st6                          # Round 6 Saturday (st6), see ST6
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
from recipes import L2Recipe, best_known_recipe, envelope, spec_from_model, step_scores, system_data  # noqa: E402
from layers import (ad_auction_reach, epidemic_seirs, hospital_queue_mbenv, hospital_queue_rdrain,  # noqa: E402
                    market_price_desat, market_trade_stock, power_grid_satclamp, power_grid_tcl,
                    social_contagion_compartments, supply_chain_order0,
                    traffic_demand_flow, traffic_empty_gate, wildlife_restart, wildlife_rtail)
import reserve_data  # noqa: E402

VERSION = "st1"
SYSTEMS_ST = ("reservoir", "market", "ad_auction")
VERSION2 = "st2"
VERSION3 = "st3"
VERSION4 = "st4"
VERSION5 = "st5"
VERSION6 = "st6"


def _runtime(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "runtime" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RT_L2S = _runtime("l2st_predict")
RT_L1S = _runtime("l1st_predict")
RT_L2V1S = _runtime("l2v1st_predict")
RUNTIME = {"l2v0": ("l2st_predict.py", RT_L2S), "l1v0": ("l1st_predict.py", RT_L1S),
           "l2v1": ("l2v1st_predict.py", RT_L2V1S)}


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

# ------------------------------------------------------------------ Round 3 (rung st2): layer chains
# kind -> fit(sd, train, base_pred): layer params from the fold's training rows; base_pred(run) is the chain's output
# so far (only market_trade_stock uses it: its driver is the best-public price). Round 3 layers: src/layers/*.py.
CHAIN_FIT = {
    "reservoir_sf": lambda sd, train, bp: fit_reservoir(sd, train),
    "market_depth": lambda sd, train, bp: fit_market(sd, train),
    "auction_capkill": lambda sd, train, bp: fit_ad_auction(sd, train),
    "traffic_empty_gate": lambda sd, train, bp: traffic_empty_gate.fit(sd, train),
    "power_grid_satclamp": lambda sd, train, bp: power_grid_satclamp.fit(sd, train),
    "market_trade_stock": lambda sd, train, bp: market_trade_stock.fit(sd, train, base_pred=bp),
    "hospital_queue_mbenv": lambda sd, train, bp: hospital_queue_mbenv.fit(sd, train),
    "supply_chain_order0": lambda sd, train, bp: supply_chain_order0.fit(sd, train),
    "wildlife_rtail": lambda sd, train, bp: wildlife_rtail.fit(sd, train),
    "epidemic_seirs": lambda sd, train, bp: epidemic_seirs.fit(sd, train),
    "social_contagion_compartments": lambda sd, train, bp: social_contagion_compartments.fit(sd, train),
    "ad_auction_reach": lambda sd, train, bp: ad_auction_reach.fit(sd, train),
    "traffic_demand_flow": lambda sd, train, bp: traffic_demand_flow.fit(sd, train),
    "hospital_queue_rdrain": lambda sd, train, bp: hospital_queue_rdrain.fit(sd, train),
    "wildlife_restart": lambda sd, train, bp: wildlife_restart.fit(sd, train),
    "power_grid_tcl": lambda sd, train, bp: power_grid_tcl.fit(sd, train),
    "market_price_desat": lambda sd, train, bp: market_price_desat.fit(sd, train, base_pred=bp),
}
# Round 3 selection (2026-09-25; Shadow builders + adversarial verifiers + 3-judge panel): chain per system,
# starting with any st1 layer the best-public model already carries.
ST2 = {"traffic": ["traffic_empty_gate"], "power_grid": ["power_grid_satclamp"],
       "market": ["market_depth", "market_trade_stock"], "hospital_queue": ["hospital_queue_mbenv"],
       "supply_chain": ["supply_chain_order0"], "wildlife": ["wildlife_rtail"]}
# Round 4 selection (2026-09-25; Shadow builders + adversarial verifiers + 3-judge panel).
ST3 = {"epidemic": ["epidemic_seirs"], "social_contagion": ["social_contagion_compartments"],
       "ad_auction": ["auction_capkill", "ad_auction_reach"]}
# Round 5 selection (2026-09-25; Shadow diagnosticians + two builders per system + adversarial verifiers + 3-judge panel).
ST4 = {"traffic": ["traffic_empty_gate", "traffic_demand_flow"],
       "hospital_queue": ["hospital_queue_mbenv", "hospital_queue_rdrain"],
       "wildlife": ["wildlife_rtail", "wildlife_restart"]}
# Round 6 (Friday slot-harvest, 2026-09-25): already-built candidates re-checked against the current best-public.
ST5 = {"power_grid": ["power_grid_satclamp", "power_grid_tcl"]}
# Round 6 (Saturday 2026-09-26, after the Wave-1 long-run extensions): at most one change per system on the current
# best-public chain, pre-registered in Shadow before any gate score. ST6_REPLACES: a Round-6 kind that takes the
# place of a best-public layer at the same chain position (a refit, or a successor law). ST6_W1: Round-6 kinds whose
# DEPLOYMENT fit adds E103L's Wave-1 extension rows (src/reserve_data.py), as fit(sd, w1_train, base_pred, train) with
# train = the data/runs deployment rows; gate folds never see W1 rows.
ST6 = {"market": ["market_depth", "market_trade_stock", "market_price_desat"]}
ST6_REPLACES = {}
ST6_W1 = {"market_price_desat": lambda sd, w1, bp, train: market_price_desat.fit(sd, w1, base_pred=bp)}
CHAINS = {VERSION2: ST2, VERSION3: ST3, VERSION4: ST4, VERSION5: ST5, VERSION6: ST6}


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


class ChainRecipe:
    """Root model + an ordered chain of structure layers (rung st2), each fitted on the fold's training rows on top of
    the chain so far. root: a fixed model dict (uploaded l2v0, or a frozen best-public model for deployment exports),
    an L1Recipe or an L2Recipe (refitted per fold exactly as the best-known recipe). Predictions: the root forecast,
    then the deployed runtime's structure() over the fitted layers (parity by construction)."""

    def __init__(self, system, root, root_version, kinds, name):
        self.system, self.root, self.kinds, self.name = system, root, list(kinds), name
        self.rt = RUNTIME[root_version][1]

    def fit(self, sd, train, w1_train=None):
        """w1_train (deployment only): the training set with E103L's Wave-1 extension, used by the ST6_W1 kinds."""
        if isinstance(self.root, dict):
            model = self.root

            def base(run):
                return self.rt.forecast(model, run["actions"], run["initial"])
        else:
            base = self.root.fit(sd, train)
        layers = []
        for kind in self.kinds:
            def so_far(run, done=list(layers)):
                return self.rt.structure({"structure": done}, run["actions"], run["initial"], base(run))
            if w1_train is not None and kind in ST6_W1:
                layers.append(ST6_W1[kind](sd, w1_train, so_far, train))
            else:
                layers.append(CHAIN_FIT[kind](sd, train, so_far))
        self.layers = layers
        return lambda run: self.rt.structure({"structure": layers}, run["actions"], run["initial"], base(run))


def _root_model(model):
    """The root (pre-structure) model inside a released structure model."""
    root = {k: v for k, v in model.items() if k not in ("structure", "base_version", "root_version")}
    root["version"] = model.get("root_version", model.get("base_version"))
    return root


def _root_recipe(model, root_version):
    if root_version == "l2v0":
        return _root_model(model)
    if root_version.startswith("l1"):
        from l1 import L1Recipe      # lazy: l1 imports recipes
        return L1Recipe(model["config"])
    if root_version == "l2v1":
        return L2Recipe(spec_from_model(_root_model(model)), "l2v1-root")
    raise ValueError(f"no root recipe for {root_version!r}")


def best_recipe(system, model, name):
    """Recipe behind a released structure model (used by recipes.best_known_recipe once it is best-known)."""
    if isinstance(model.get("structure"), list):                     # st2: root + ordered layers
        rv = model["root_version"]
        return ChainRecipe(system, _root_recipe(model, rv), rv, [s["kind"] for s in model["structure"]], name)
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


def run_chain(system, version=VERSION2):
    """Rounds 3-6: the best-public model (root + any earlier layers) plus the round's new layer, gated and released as
    `version`."""
    from l1 import ALT_SEEDS, L1Recipe      # lazy: l1 imports recipes
    meta = load()[system]
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    sd = system_data(system, meta, census)
    reg = json.loads((ROOT / "models" / "best_known.json").read_text())[system]
    best = json.loads((ROOT / "models" / "release" / "best_public" / system / "model.json").read_text())
    kinds = CHAINS[version][system]
    if "structure" in best:                                         # structured incumbent: keep its root and layer(s)
        prior = best["structure"] if isinstance(best["structure"], list) else [best["structure"]]
        if version == VERSION6:                                     # prior layers keep their order; a Round-6 kind
            eff = [ST6_REPLACES.get(k, k) for k in kinds]            # may be appended, inserted or replace one
            assert [k for k in eff if k in {s["kind"] for s in prior}] == [s["kind"] for s in prior], (system, prior, kinds)
        else:
            assert [s["kind"] for s in prior] == kinds[:len(prior)], (system, prior, kinds)
        root_version = best.get("root_version", best["base_version"])
    else:
        prior, root_version = [], reg["best_version"]
    root_model = _root_model(best) if "structure" in best else best
    inc = best_known_recipe(system)
    if root_version == "l2v0":
        root = root_model
    elif root_version.startswith("l1") or root_version == "l2v1":
        # the incumbent's per-fold root recipe (shared fits): the recipe itself, or the root under its layers
        root = inc.base if isinstance(inc, LayerRecipe) else inc.root if isinstance(inc, ChainRecipe) else inc
    else:
        raise ValueError(f"{system}: no chain root for {root_version!r}")
    cand = ChainRecipe(system, root, root_version, kinds, f"{system}:{version}")
    alt = (ChainRecipe(system, L1Recipe(root_model["config"], seeds=ALT_SEEDS), root_version, kinds,
                       f"{system}:{version}:alt") if root_version.startswith("l1") else None)
    rec = gate.judge(sd, cand, inc, cand_alt=alt)
    obs_c, cat_c = hol_detail(sd, cand)
    obs_i, cat_i = hol_detail(sd, inc)
    dep = ChainRecipe(system, json.loads(json.dumps(root_model)), root_version, kinds, f"{system}:{version}:deploy")
    w1 = reserve_data.deploy_train(sd) if version == VERSION6 and any(k in ST6_W1 for k in kinds) else None
    dep.fit(sd, [(r, None) for r in sd["runs"]], w1_train=w1)      # layers on all runs, over the frozen best-public root
    if prior and version == VERSION6:                               # every kept best-public layer refits byte-identically
        frozen = {s["kind"]: s for s in prior}
        kept = [(k, lay) for k, lay in zip(kinds, json.loads(json.dumps(dep.layers))) if k in frozen]
        assert len(kept) == len(prior) - sum(k in ST6_REPLACES for k in kinds), (system, kinds)
        assert all(lay == frozen[k] for k, lay in kept), f"{system}: refitted best-public layer != best-public"
    elif prior:
        assert json.loads(json.dumps(dep.layers[:len(prior)])) == prior, f"{system}: refitted st1 layer != best-public"
    final = {**root_model, "version": version, "root_version": root_version, "base_version": reg["best_version"],
             "structure": json.loads(json.dumps(dep.layers))}
    if w1 is not None:                                              # record the deployment data scope in the block
        t1 = 1150 + len(reserve_data.load_w1(system)["actions"])
        for k, lay in zip(kinds, final["structure"]):
            if k in ST6_W1:
                lay["deploy_scope"] = f"data/runs short runs + E103L extended with W1 (t1151-{t1}); base frozen at best-public"
    d = ROOT / "models" / system / version
    d.mkdir(parents=True, exist_ok=True)
    (d / "model.json").write_text(json.dumps(final))
    shutil.copy(ROOT / "runtime" / RUNTIME[root_version][0], d / "predict.py")
    metrics = {"base": f"best_public {reg['best_version']} ({reg['best_zip']})", "incumbent": inc.name, "chain": kinds,
               "screen": rec, "hol_by_observable": {"candidate": obs_c, "incumbent": obs_i},
               "hol_by_category": {"candidate": cat_c, "incumbent": cat_i}, "layers": final["structure"]}
    if version == VERSION6:
        metrics["w1_deploy_fit"] = [k for k in kinds if k in ST6_W1]
        metrics["replaces"] = {k: ST6_REPLACES[k] for k in kinds if k in ST6_REPLACES}
    (d / "metrics.json").write_text(json.dumps(metrics, indent=1))
    rd = ROOT / "models" / "release" / version / system
    if rd.exists():
        ledger.guard_release_dir(rd)
        shutil.rmtree(rd)
    shutil.copytree(d, rd, ignore=shutil.ignore_patterns("metrics.json"))
    return system, metrics


def _run(job):
    system, version = job
    return run_system(system) if version == VERSION else run_chain(system, version)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default=VERSION6, choices=[VERSION, VERSION2, VERSION3, VERSION4, VERSION5, VERSION6])
    ap.add_argument("--systems")
    ap.add_argument("--procs", type=int, default=3)
    args = ap.parse_args()
    default = SYSTEMS_ST if args.version == VERSION else tuple(CHAINS[args.version])
    systems = [s for s in (args.systems or ",".join(default)).split(",") if s]
    with Pool(min(args.procs, len(systems))) as pool:
        results = dict(pool.map(_run, [(s, args.version) for s in systems]))
    path = ROOT / "models" / f"{args.version}_summary.json"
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
