"""Build the calibrated wildlife W1 pick and the gated W2 follow-up (PUBLIC_TOP5_PUSH; new folders under candW/ only).

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/wildlife/w2_wl_refuge_build.py

Source: w2_wl_refuge_src.py (wl_refuge_w1 plus an optional h_min gate, default 0 = the w1 behaviour). Layers appended last.
A  = w1_refuge_pinC          : R9 + north pin-mode refuge law with r0 0.1598 -> 0.1526, calibrated so the law's hunted
                               equilibrium matches the local floor-corner tails (P1 q7/h.1/c1 and E103L q6.92/h.12/c.73
                               end at 7.4 / 7.6; uncalibrated law 8.1 / 8.7 with leave-out bias +0.6..+1.0).
B  = w2_southh1_onA          : A  + south refuge law (mode below, x_s 30, t >= 100) only on h >= 0.9 hunting rows.
B' = w2_southh1_alone        : R9 + the same south layer.
"""
import copy
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import w1_wl_refuge_build as wb  # noqa: E402

SRC = (Path(__file__).with_name("w2_wl_refuge_src.py")).read_text()
NORTH = copy.deepcopy(wb.NORTH)
NORTH["params"]["prey_north"]["r0"] = 0.1526
NORTH["fit"] += "; r0 calibrated 0.1598 -> 0.1526 to the floor-corner tails (x* 7.0 at q7/h.1/c1)"
SOUTH = copy.deepcopy(wb.SOUTH)
SOUTH["h_min"] = 0.9
SOUTH["fit"] += "; gated to h >= 0.9 (P1-corner south bias excluded)"


def write(name, model):
    d = wb.OUT / name
    if d.exists():
        raise SystemExit(f"{d} exists; refusing to overwrite")
    d.mkdir(parents=True)
    shutil.copytree(wb.BASE / "alt", d / "alt")
    (d / "predict.py").write_text((wb.BASE / "predict.py").read_text().rstrip("\n") + "\n" + SRC)
    (d / "model.json").write_text(json.dumps(model))


def append(m, layer):
    m = copy.deepcopy(m)
    m["structure"].append(copy.deepcopy(layer))
    return m


def main():
    m0 = json.loads((wb.BASE / "model.json").read_text())
    ma = append(m0, NORTH)
    write("w1_refuge_pinC", ma)
    write("w2_southh1_onA", append(ma, SOUTH))
    write("w2_southh1_alone", append(m0, SOUTH))


if __name__ == "__main__":
    main()
