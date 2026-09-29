"""R7/R8 builder: copies a base folder (predict.py + model.json only) and appends candidate-local layers.
  r7_wcap             = R6 + hq_wcap_r7    (settled-hold upper Little guard on wait)
  r8_wfloor_onA       = r7_wcap + hq_wfloor_r8   (settled-hold lower Little guard on wait)
  r8_wfloor_alone     = R6 + hq_wfloor_r8
Writes only new folders under models/release/top5/cand7/hospital_queue/."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R6 = ROOT / "models/release/top5/R6/hospital_queue"
OUT = ROOT / "models/release/top5/cand7/hospital_queue"
FL = 22.66386785888851
GATE = {"FL": FL, "a0": 25.0, "a1": 20.0, "L": 20, "dq": 12.0, "qmin": 120.0, "dgmax": 0.6, "tau": 10.0, "emin": 0.3}
WC = dict({"kind": "hq_wcap_r7", "kmax": 1.35}, **GATE)
WF = dict({"kind": "hq_wfloor_r8", "kmin": 0.9}, **GATE)
SRC = {"hq_wcap_r7": (HERE / "r7_wcap_layer.py.txt").read_text(), "hq_wfloor_r8": (HERE / "r8_wfloor_layer.py.txt").read_text()}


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
    a = build(R6, "r7_wcap", [WC])
    build(a, "r8_wfloor_onA", [WF])
    build(R6, "r8_wfloor_alone", [WF])
