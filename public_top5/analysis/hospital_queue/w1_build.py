"""Build candW hospital_queue folders (never touches the base)."""
import copy, json, shutil, sys
from pathlib import Path
ROOT = Path("<repo>")
HERE = Path(__file__).parent
BASE = ROOT / "models/release/top5/R9/hospital_queue"
OUTD = ROOT / "models/release/top5/candW/hospital_queue"
LAYER = (HERE / "dident_layer.py.txt").read_text()
FL = 22.66386785888851

def build(name, dident=None, qfloor=None, out_root=OUTD):
    out = out_root / name
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    src = (BASE / "predict.py").read_text()
    m = json.loads((BASE / "model.json").read_text())
    st = m["structure"]
    assert st[-1]["kind"] == "pub_knob"
    if dident is not None:
        src += LAYER
        st.insert(len(st) - 1, dict({"kind": "hq_dident_w1", "FL": FL}, **dident))
    if qfloor is not None:
        st[-1] = copy.deepcopy(st[-1])
        st[-1]["ops"].append({"obs": "queue", "type": "floor", "v": qfloor})
    m["version"] = "top5-candW-" + name
    (out / "predict.py").write_text(src)
    (out / "model.json").write_text(json.dumps(m))
    return out

if __name__ == "__main__":
    import ast
    cfg = json.loads(sys.argv[1])
    root = Path(sys.argv[2]) if len(sys.argv) > 2 else OUTD
    for name, kw in cfg.items():
        print(build(name, out_root=root, **kw))
