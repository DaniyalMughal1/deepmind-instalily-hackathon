"""R5/R6 builder: copies a base folder (predict.py + model.json only) and appends candidate-local layers.
  r5_dfloor           = R4 + hq_dfloor_r5
  r6_wguard_onA       = r5_dfloor + hq_wguard_r6
  r6_wguard_alone     = R4 + hq_wguard_r6
Writes only new folders under models/release/top5/cand5/hospital_queue/."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R4 = ROOT / "models/release/top5/R4/hospital_queue"
OUT = ROOT / "models/release/top5/cand5/hospital_queue"
CAP = json.loads((HERE / "r4_capmean2_f0.json").read_text())
FL = 22.66386785888851
DF = {"kind": "hq_dfloor_r5", "dfl": 0.05, "qsat": 150.0, "tau_o": 10.0,
      "g_knots": CAP["g_knots"], "g": CAP["g"], "b": CAP["b"]}
WG = {"kind": "hq_wguard_r6", "FL": FL, "c": 1.2, "tau": 30.0, "tw": 12.0, "r_up": 1.5, "emin": 0.3, "wmax": 400.0,
      "qmin": 120.0, "dlo": 0.3, "tau_o": 10.0, "g_knots": CAP["g_knots"], "g": CAP["g"], "b": CAP["b"]}
SRC = {"hq_dfloor_r5": (HERE / "r5_layers.py.txt").read_text(), "hq_wguard_r6": (HERE / "r6_wguard_layer.py.txt").read_text()}


def build(base, name, layers):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=False)
    py = (base / "predict.py").read_text()
    m = json.loads((base / "model.json").read_text())
    for lay in layers:
        py = py.rstrip("\n") + "\n" + SRC[lay["kind"]]
        m["structure"].append(lay)
    (d / "predict.py").write_text(py)
    (d / "model.json").write_text(json.dumps(m))
    return d


if __name__ == "__main__":
    a = build(R4, "r5_dfloor", [DF])
    build(a, "r6_wguard_onA", [WG])
    build(R4, "r6_wguard_alone", [WG])
