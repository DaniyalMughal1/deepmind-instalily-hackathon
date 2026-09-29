"""Build the wildlife W1 / W2 candidates (PUBLIC_TOP5_PUSH lane; writes only new folders under models/release/top5/candW/).

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/wildlife/w1_wl_refuge_build.py

A  = w1_refuge_pin          : R9 + wl_refuge_w1 (prey_north, mode pin): rows pinned on the gated-law floor 8.771 follow the
                              refuge-harvest law (fit: one-step lstsq on every local q>=5 row with north prey < 30).
B  = w2_south_refuge_onA    : A  + wl_refuge_w1 (prey_south, mode below, x_s 30, t >= 100).
B' = w2_south_refuge_alone  : R9 + the same south layer.
Both layers are inserted right before wl_food_r7 (after the predator laws, so predators are bit-identical).
"""
import copy
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "models/release/top5/R9/wildlife"
OUT = ROOT / "models/release/top5/candW/wildlife"
SRC = (Path(__file__).with_name("w1_wl_refuge_src.py")).read_text()
FL_N = 8.770936234351337

NORTH = {"kind": "wl_refuge_w1", "mode": "pin", "q_min": 5.0, "t_min": 1,
         "params": {"prey_north": {"r0": 0.1598, "dh": 0.1118, "dc": 0.0105, "H": 23.1709, "m": 2.6807,
                                   "fl": FL_N, "tol": 1e-6, "lo": 3.0, "hi": 40.0}},
         "fit": "one-step lstsq (absolute residual) on 194 local rows q>=5, north prey<30 (E103L, P1, E101A); "
                "leave-segment-out sims: P1 floor tail |err| 0.34, recovery q5.04/h.28/c0 rises (8.4->10.1, truth 13.8)"}
SOUTH = {"kind": "wl_refuge_w1", "mode": "below", "q_min": 5.0, "t_min": 100,
         "params": {"prey_south": {"r0": 0.1129, "dh": 0.0645, "dc": 0.0095, "H": 23.3417, "m": 2.4661,
                                   "fl": -1000.0, "tol": 1e-6, "lo": 3.0, "hi": 40.0, "x_s": 30.0}},
         "fit": "one-step lstsq on 312 local rows q>=5, south prey<30; leave-segment-out: h=1 q5.5 28.8 vs truth 26.4 "
                "(R9 52), q8 13.0 vs 9.1 (R9 17.0), q6.92 13.7 vs 12.1"}


def insert(m, layer):
    m = copy.deepcopy(m)
    s = m["structure"]
    k = [i for i, x in enumerate(s) if x["kind"] == "wl_food_r7"][0]
    s.insert(k, copy.deepcopy(layer))
    return m


def write(name, model):
    d = OUT / name
    if d.exists():
        raise SystemExit(f"{d} exists; refusing to overwrite")
    d.mkdir(parents=True)
    shutil.copytree(BASE / "alt", d / "alt")
    (d / "predict.py").write_text((BASE / "predict.py").read_text().rstrip("\n") + "\n" + SRC)
    (d / "model.json").write_text(json.dumps(model))
    return d


def main():
    m0 = json.loads((BASE / "model.json").read_text())
    ma = insert(m0, NORTH)
    write("w1_refuge_pin", ma)
    write("w2_south_refuge_onA", insert(ma, SOUTH))
    write("w2_south_refuge_alone", insert(m0, SOUTH))


if __name__ == "__main__":
    main()
