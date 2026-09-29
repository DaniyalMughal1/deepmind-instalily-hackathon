import json, shutil
from pathlib import Path
ROOT = Path("<repo>")
S = Path("/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad")
BASE = ROOT / "models/release/top5/R8/supply_chain"
LAYER = (S / "scw/retload_layer.py").read_text()
PH = {"kind": "sc_ret_load", "EPS": 1.0, "K": 0.0226, "D_LO": 15.5, "D_HI": 24.0, "R_LO": 0.35, "R_HI": 1.2, "K_POST": 30, "TAU": 40.0}
OUT = ROOT / "models/release/top5/candW/supply_chain"
def build(name, J):
    d = OUT / name
    assert not d.exists(), d
    d.mkdir(parents=True)
    src = (BASE / "predict.py").read_text()
    assert "sc_ret_load" not in src
    (d / "predict.py").write_text(src.rstrip("\n") + "\n" + LAYER)
    m = json.loads((BASE / "model.json").read_text())
    m["structure"].append(dict(PH, J_MAX=J))
    (d / "model.json").write_text(json.dumps(m))
    print("built", d)
build("w1_retload_j60", 60)
build("w2_retloadJ_onA", 120)
build("w2_retloadJ_alone", 25)
