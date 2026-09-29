"""Build the wildlife W1 / W2 candidates with the refuge layers APPENDED LAST (after wl_food_r7), so the post-hunt
reference rebound and the predators stay bit-identical to R9 and only hunting rows change.

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/wildlife/w1_wl_refuge_build_e.py

A  = w1_refuge_pinE          : R9 + wl_refuge_w1 (prey_north, mode pin) appended last.
B  = w2_south_refugeE_onA    : A  + wl_refuge_w1 (prey_south, mode below, x_s 30, t >= 100) appended last.
B' = w2_south_refugeE_alone  : R9 + the same south layer appended last.
Layer parameters: see w1_wl_refuge_build.py (NORTH, SOUTH).
"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import w1_wl_refuge_build as wb  # noqa: E402


def append(m, layer):
    m = copy.deepcopy(m)
    m["structure"].append(copy.deepcopy(layer))
    return m


def main():
    m0 = json.loads((wb.BASE / "model.json").read_text())
    ma = append(m0, wb.NORTH)
    wb.write("w1_refuge_pinE", ma)
    wb.write("w2_south_refugeE_onA", append(ma, wb.SOUTH))
    wb.write("w2_south_refugeE_alone", append(m0, wb.SOUTH))


if __name__ == "__main__":
    main()
