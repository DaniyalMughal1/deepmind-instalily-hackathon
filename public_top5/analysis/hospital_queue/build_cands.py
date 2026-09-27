"""Build the hospital_queue PUBLIC_TOP5 candidates from the public-max base R1 (copies; never edits the base).

  dglevel     R1 knob removed, dg<0.4 saturated-level law (H_cap form A) on queue + Little-ratio wait (w = 1)
  dgl_blend50 R1 knob kept inside the new layer, output = 0.5 * knob(c 0.45) + 0.5 * law
  c036        R1 with the knob c 0.45 -> 0.36 (public parabola vertex)
  _parity_w0  (scratch only) layer with w = 0, c = 0.45: must be bit-identical to R1"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

BASE = ROOT / "models/release/top5/R1/hospital_queue"
OUT = ROOT / "models/release/top5/cand/hospital_queue"
LAYER = (HERE / "hq_dglevel_layer.py.txt").read_text()
LAW = {"kind": "hq_dglevel_top5", "FL": 22.66386785888851, "L1": 158.6, "L2": 207.25, "L3": 309.8589,
       "tau_dn": 20.0, "tau_up": 48.0, "x0": 0.4, "span": 0.3}


def make(name, root, model_fn, layer):
    d = root / name
    d.mkdir(parents=True, exist_ok=False)
    src = (BASE / "predict.py").read_text()
    (d / "predict.py").write_text(src + LAYER if layer else src)
    m = json.loads((BASE / "model.json").read_text())
    model_fn(m)
    (d / "model.json").write_text(json.dumps(m))
    for p in d.iterdir():
        p.chmod(0o644)
    return {"folder": str(d.relative_to(ROOT)) if ROOT in d.parents else str(d), "sha": folder_sha(d)}


def swap(w, c):
    def fn(m):
        assert m["structure"][2]["kind"] == "pub_knob"
        m["structure"] = m["structure"][:2] + [dict(LAW, w=w, c=c)]
        m["version"] = "top5-cand"
    return fn


def set_c(c):
    def fn(m):
        for op in m["structure"][2]["ops"]:
            assert op["c"] == 0.45
            op["c"] = c
        m["version"] = "top5-cand"
    return fn


which = sys.argv[1:]
res = {}
if "parity" in which:
    SCR = Path("/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad")
    res["parity_w0"] = make("hq_parity_w0", SCR, swap(0.0, 0.45), True)
if "dglevel" in which:
    res["dglevel"] = make("dglevel", OUT, swap(1.0, 0.0), True)
if "dgl_blend50" in which:
    res["dgl_blend50"] = make("dgl_blend50", OUT, swap(0.5, 0.45), True)
if "c036" in which:
    res["c036"] = make("c036", OUT, set_c(0.36), False)
sys.stdout.write(json.dumps(res, indent=1) + "\n")
