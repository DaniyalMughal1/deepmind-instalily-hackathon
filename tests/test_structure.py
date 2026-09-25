"""Structure add-on (st1) checks on the released folders: the base outputs are the best-public model's byte for byte,
the layer's identities hold on any schedule, and predict() stays on the primary tier for awkward inputs."""
import importlib.util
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

LAYER_OBS = {"reservoir": ("level", "inflow", "outflow"), "market": ("depth",), "ad_auction": ("spend", "win_rate")}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def released(system):
    d = ROOT / "models" / "release" / "st1" / system
    if not (d / "model.json").exists():
        pytest.skip(f"no released st1 folder for {system}")
    return d


def schedules(meta, rng):
    return [category_mimic(meta, k, 4000, rng) for k in ("sustained", "order", "recovery", "composition")]


@pytest.mark.parametrize("system", sorted(LAYER_OBS))
def test_base_is_best_public_and_layer_only_touches_its_observables(system):
    d = released(system)
    meta = load()[system]
    st = module(d / "predict.py", f"st_{system}")
    model = json.loads((d / "model.json").read_text())
    bp = ROOT / "models" / "release" / "best_public" / system
    base_model = json.loads((bp / "model.json").read_text())
    inc = module(bp / "predict.py", f"inc_{system}")
    assert {k: v for k, v in model.items() if k not in ("structure", "version", "base_version")} == \
           {k: v for k, v in base_model.items() if k != "version"}
    rng = np.random.default_rng(3)
    stats = json.loads((ROOT / "static" / "census_summary.json").read_text())[system]["stats"]
    init = {o: float(stats[o]["mean"]) for o in model["obs"]}
    for acts in schedules(meta, rng):
        a = inc.forecast(base_model, acts, init) if system == "ad_auction" else inc.forecast(base_model, acts)
        b = st.forecast(model, acts, init)
        for o in model["obs"]:
            if o not in LAYER_OBS[system]:
                assert np.array_equal(a[o], b[o]), o
        if system != "ad_auction":         # the auction identities bind only where spend > cap or bid == 0
            assert any(not np.array_equal(a[o], b[o]) for o in LAYER_OBS[system])


def test_auction_identities():
    d = released("ad_auction")
    meta = load()["ad_auction"]
    st = module(d / "predict.py", "st_ad")
    model = json.loads((d / "model.json").read_text())
    rng = np.random.default_rng(5)
    for acts in schedules(meta, rng):
        acts = [dict(a) for a in acts]
        for a in acts[::97]:
            a["bid"] = 0.0
        out = st.forecast(model, acts, {})
        bid = np.array([a["bid"] for a in acts])
        cap = np.array([a["budget_cap"] for a in acts])
        assert np.all(out["spend"] <= cap + 1e-12)
        assert np.all(out["spend"][bid == 0] == 0) and np.all(out["win_rate"][bid == 0] == 0)


def test_reservoir_balance_bounds():
    d = released("reservoir")
    meta = load()["reservoir"]
    st = module(d / "predict.py", "st_res")
    model = json.loads((d / "model.json").read_text())
    s = model["structure"]
    for acts in schedules(meta, np.random.default_rng(7)):
        out = st.forecast(model, acts, {"level": 450.0})
        assert np.all(out["level"] >= 0) and np.all(out["level"] <= s["Lcap"] + 1e-9)
        assert np.all(out["outflow"] >= 0)
        assert np.all(np.isfinite(out["inflow"]))


@pytest.mark.parametrize("system", sorted(LAYER_OBS))
def test_predict_primary_on_awkward_inputs(system):
    d = released(system)
    meta = load()[system]
    st = module(d / "predict.py", f"st_p_{system}")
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
