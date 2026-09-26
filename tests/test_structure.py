"""Structure add-on (st1-st6) checks on the released folders: the base outputs are those of the model the layer was
built on, byte for byte; the layer's identities hold on any schedule; predict() stays on the primary tier for awkward
inputs."""
import importlib.util
import inspect
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from kitmeta import load  # noqa: E402
from schedules import category_mimic  # noqa: E402

# (version, system) -> (release folder the layer was built on, observables the layer may change)
CASES = {
    ("st1", "reservoir"): ("l2v0", ("level", "inflow", "outflow")),
    ("st1", "market"): ("l2v0", ("depth",)),
    ("st1", "ad_auction"): ("l1v0", ("spend", "win_rate")),
    ("st2", "traffic"): ("l2v0", ("flow_a", "flow_b", "speed_a", "speed_b")),
    ("st2", "power_grid"): ("l1v0", ("renewable_share",)),
    ("st2", "market"): ("st1", ("volume",)),
    ("st2", "hospital_queue"): ("l2v1", ("queue", "discharges")),
    ("st2", "supply_chain"): ("l2v0", ("shipments", "inventory_supplier", "inventory_retail")),
    ("st2", "wildlife"): ("l2v0", ("prey_north", "prey_south")),
    ("st3", "epidemic"): ("l1v0", ("daily_cases", "hospital_load")),
    ("st3", "social_contagion"): ("l2v1", ("adopters_a", "adopters_b")),
    ("st3", "ad_auction"): ("st1", ("spend",)),
    ("st4", "traffic"): ("st2", ("flow_a", "flow_b")),
    ("st4", "hospital_queue"): ("st2", ("queue",)),
    ("st4", "wildlife"): ("st2", ("prey_north", "prey_south")),
    ("st5", "power_grid"): ("st2", ("load",)),
    ("st6", "market"): ("st2", ("price",)),
}
MAY_NOT_BIND = {("st1", "ad_auction"), ("st2", "power_grid"), ("st2", "wildlife")}   # layers that act only in some regimes
STRUCT_KEYS = ("structure", "version", "base_version", "root_version")


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def released(version, system):
    d = ROOT / "models" / "release" / version / system
    if not (d / "model.json").exists():
        pytest.skip(f"no released {version} folder for {system}")
    return d


def forecast(mod, model, acts, init):
    return mod.forecast(model, acts, init) if len(inspect.signature(mod.forecast).parameters) >= 3 else mod.forecast(model, acts)


def schedules(meta, rng):
    return [category_mimic(meta, k, 4000, rng) for k in ("sustained", "order", "recovery", "composition")]


def strip(model):
    return {k: v for k, v in model.items() if k not in STRUCT_KEYS}


@pytest.mark.parametrize("version,system", sorted(CASES))
def test_base_is_the_built_on_model_and_layer_only_touches_its_observables(version, system):
    d = released(version, system)
    ref_version, layer_obs = CASES[(version, system)]
    meta = load()[system]
    st = module(d / "predict.py", f"st_{version}_{system}")
    model = json.loads((d / "model.json").read_text())
    rd = ROOT / "models" / "release" / ref_version / system
    ref_model = json.loads((rd / "model.json").read_text())
    ref = module(rd / "predict.py", f"ref_{version}_{system}")
    assert strip(model) == strip(ref_model)
    stats = json.loads((ROOT / "static" / "census_summary.json").read_text())[system]["stats"]
    init = {o: float(stats[o]["mean"]) for o in model["obs"]}
    moved = False
    for acts in schedules(meta, np.random.default_rng(3)):
        a = forecast(ref, json.loads(json.dumps(ref_model)), acts, init)
        b = st.forecast(json.loads(json.dumps(model)), acts, init)
        for o in model["obs"]:
            if o not in layer_obs:
                assert np.array_equal(a[o], b[o]), o
        moved |= any(not np.array_equal(a[o], b[o]) for o in layer_obs)
    assert moved or (version, system) in MAY_NOT_BIND


def test_auction_identities():
    d = released("st1", "ad_auction")
    meta = load()["ad_auction"]
    st = module(d / "predict.py", "st_ad")
    model = json.loads((d / "model.json").read_text())
    for acts in schedules(meta, np.random.default_rng(5)):
        acts = [dict(a) for a in acts]
        for a in acts[::97]:
            a["bid"] = 0.0
        out = st.forecast(model, acts, {})
        bid = np.array([a["bid"] for a in acts])
        cap = np.array([a["budget_cap"] for a in acts])
        assert np.all(out["spend"] <= cap + 1e-12)
        assert np.all(out["spend"][bid == 0] == 0) and np.all(out["win_rate"][bid == 0] == 0)


def test_reservoir_balance_bounds():
    d = released("st1", "reservoir")
    meta = load()["reservoir"]
    st = module(d / "predict.py", "st_res")
    model = json.loads((d / "model.json").read_text())
    s = model["structure"]
    for acts in schedules(meta, np.random.default_rng(7)):
        out = st.forecast(model, acts, {"level": 450.0})
        assert np.all(out["level"] >= 0) and np.all(out["level"] <= s["Lcap"] + 1e-9)
        assert np.all(out["outflow"] >= 0)
        assert np.all(np.isfinite(out["inflow"]))


def test_chain_runtime_layers_match_the_layer_modules():
    """The runtimes embed each Round 3-6 layer's apply-side code; it must agree bit for bit with src/layers."""
    sys.path.insert(0, str(ROOT / "src"))
    import importlib as il
    rts = [module(ROOT / "runtime" / f, f"rt_{f[:-3]}") for f in ("l2st_predict.py", "l1st_predict.py", "l2v1st_predict.py")]
    for (version, system), (_, layer_obs) in CASES.items():
        if version not in ("st2", "st3", "st4", "st5", "st6"):
            continue
        d = ROOT / "models" / "release" / version / system
        if not (d / "model.json").exists():
            continue
        model = json.loads((d / "model.json").read_text())
        layer = model["structure"][-1]
        mod = il.import_module(f"layers.{layer['kind']}")
        meta = load()[system]
        rng = np.random.default_rng(11)
        for acts in schedules(meta, rng):
            base = {o: rng.uniform(0, 100, len(acts)) for o in model["obs"]}
            want = mod.apply(layer, acts, {}, dict(base))
            for rt in rts:
                got = rt._LAYERS[layer["kind"]](layer, acts, {}, dict(base))
                assert all(np.array_equal(np.asarray(got[o]), np.asarray(want[o])) for o in want), (system, rt.__name__)


@pytest.mark.parametrize("version,system", sorted(CASES))
def test_predict_primary_on_awkward_inputs(version, system):
    d = released(version, system)
    meta = load()[system]
    st = module(d / "predict.py", f"st_p_{version}_{system}")
    obs = list(json.loads((d / "model.json").read_text())["obs"])
    r = meta["r"]
    cases = [
        ({o: float("nan") for o in obs}, [dict(r)] * 50),
        ({o: 0.0 for o in obs}, [{}] * 50),                                         # every action key missing
        ({o: 1.0 for o in obs}, [dict(r)]),                                         # n = 1
        ({o: 1.0 for o in obs}, [{c: int(v) for c, v in r.items()}] * 5000),        # n = 5000, int actions
    ]
    for initial, acts in cases:
        out = st.predict(initial, acts, {})
        assert len(out) == len(acts)
        assert all(math.isfinite(v) for row in out for v in row.values())
        direct = st.forecast(st._MODEL, acts, initial)
        assert all(float(direct[o][i]) == row[o] for i, row in enumerate(out) for o in obs)
