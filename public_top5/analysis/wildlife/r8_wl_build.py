"""Build the wildlife R7 / R8 candidates (PUBLIC_TOP5_PUSH lane; writes only new folders under models/release/top5/cand7/).

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/wildlife/r8_wl_build.py

A  = r7_noknife_early_onA : R6 + gated prey law without the knife band (gmax -> -1000, as cand6 r7_noknife_onA)
                            + wl_gqh_early_r7 (the same law on t < 100 hunting rows, no knife band), inserted after
                            wildlife_gated_qh so the predator laws see the new prey.
B  = r8_predhunt_onA      : A  + wl_pred_hunt_r8 appended (predator hunting-onset band-pass, closed corridor).
B' = r8_predhunt_alone    : R6 + wl_pred_hunt_r8 appended.
Hunting-term constants: grid (tf, ts, tc) and b by score (sigma 0.35) on t in [150, 1150] rows; t > 1150 rows held out
(fit +0.0013, late +0.0202 per predator observable for tf 10, ts 30, tc 1, b 0.12).
"""
import copy
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "models/release/top5/R6/wildlife"
OUT = ROOT / "models/release/top5/cand7/wildlife"
SRC = (Path(__file__).with_name("r8_wl_layers_src.py")).read_text()

HUNT = {"kind": "wl_pred_hunt_r8", "tau_f": 10.0, "tau_s": 30.0, "tau_c": 1.0, "t_a": 100, "t_b": 150,
        "coef": {"predator_north": 0.12, "predator_south": 0.12},
        "fit": "b (EMA10(q/8) - EMA30(q/8)) (1 - c); grid tf/ts/tc + b by score (sigma 0.35) on E103L/P1 t 150..1150 "
               "after the A chain; held-out t > 1150: +0.0202 per predator obs"}


def a_model(m):
    m = copy.deepcopy(m)
    s = m["structure"]
    k = [i for i, x in enumerate(s) if x["kind"] == "wildlife_gated_qh"][0]
    g = s[k]
    g["gmax"] = {"prey_north": -1000.0, "prey_south": -1000.0}
    s.insert(k + 1, {"kind": "wl_gqh_early_r7", "params": copy.deepcopy(g["params"]), "K": copy.deepcopy(g["K"]),
                     "gmax": {"prey_north": -1000.0, "prey_south": -1000.0}, "knife_half": 0.2, "q_min": 5.0,
                     "t_hi": 100, "fit": "wildlife_gated_qh parameters unchanged; E101A/E101B t<100 hunts out of fit"})
    return m


def b_model(m):
    m = copy.deepcopy(m)
    m["structure"].append(copy.deepcopy(HUNT))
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
    ma = a_model(m0)
    write("r7_noknife_early_onA", ma)
    write("r8_predhunt_onA", b_model(ma))
    write("r8_predhunt_alone", b_model(m0))


if __name__ == "__main__":
    main()
