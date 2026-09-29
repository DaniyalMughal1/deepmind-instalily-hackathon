"""Build R7/R8 reservoir candidates into models/release/top5/cand7/reservoir (copy + append; never touches a base).
  r7_qstart          : R5 + res_qstart_r7, an outlet-quality reset start-up keyed to the initial quality reading q0:
                       quality += (a1 + b1 x) exp(-s/t1) + (a2 + b2 x) exp(-s/t2), x = clip(q0 - 0.85, -0.10, +0.08),
                       s = 0, 1, ... (step index from the reset). The R5 readout ignores q0; its reset transient was fitted
                       on P1 only (q0 0.796), so fresh resets with q0 0.83-0.91 read 0.01-0.05 higher in the first ~10
                       steps and ~0.005 higher for ~100-200 steps. Fit: all 6 reset runs, first 300 steps
                       (scratchpad q0fit2.py, mode 2, t1 6, t2 200); leave-one-run-out gain positive on 6/6 runs.
  r8_bankret_onA     : r7_qstart + res_bankret (same source and parameters as cand6/reservoir/r7_bankret_alone)
  r8_bankret_alone   : byte-identical copy of cand6/reservoir/r7_bankret_alone (R5 + res_bankret)
Metadata -> r7_build_meta.json (this folder)."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path("<repo>")
R5 = ROOT / "models/release/top5/R5/reservoir"
BR = ROOT / "models/release/top5/cand6/reservoir/r7_bankret_alone"
OUT = ROOT / "models/release/top5/cand7/reservoir"
sys.path.insert(0, str(ROOT / "public_top5/tools"))
from mkvariant import folder_sha  # noqa: E402

QSTART_SRC = '''


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 candidate layer (res_qstart_r7)
# Outlet-quality reset start-up keyed to the initial quality reading q0. The readout's reset transient was fitted on
# P1 alone (q0 0.796); fresh resets with higher readings start higher (t=1 truth 0.853-0.915 for q0 0.827-0.906) and
# relax within ~6 steps, with a small slow component (~0.005, ~200 steps). x = clip(q0 - qref, xlo, xhi), s = step
# index from the reset (0 = first forecast step). quality += (a1 + b1 x) exp(-s/t1) + (a2 + b2 x) exp(-s/t2).
# Fit: 6 reset runs, first 300 steps; leave-one-run-out gain positive on every run. Other observables unchanged.
def _res_qstart_r7(st, actions, initial, out):
    n = len(actions)
    qref = float(st["qref"])
    x = min(max(_num(initial.get("quality"), qref) - qref, float(st["xlo"])), float(st["xhi"]))
    s = np.arange(n, dtype=float)
    add = (float(st["a1"]) + float(st["b1"]) * x) * np.exp(-s / float(st["t1"]))
    add = add + (float(st["a2"]) + float(st["b2"]) * x) * np.exp(-s / float(st["t2"]))
    q = np.asarray(out["quality"], dtype=float) + add
    out["quality"] = np.clip(q, float(st.get("lo", 0.0)), float(st.get("hi", 1.0)))
    return out


_LAYERS["res_qstart_r7"] = _res_qstart_r7
'''

QSTART = {"kind": "res_qstart_r7", "qref": 0.85, "xlo": -0.10, "xhi": 0.08, "t1": 6.0, "t2": 200.0,
          "a1": 0.0249, "b1": 0.5993, "a2": 0.0048, "b2": 0.0179, "lo": 0.0, "hi": 1.0}


def bankret_src():
    txt = (BR / "predict.py").read_text()
    base = (R5 / "predict.py").read_text()
    assert txt.startswith(base)
    return txt[len(base):]


def bankret_entry():
    m = json.loads((BR / "model.json").read_text())
    e = [x for x in m["structure"] if x["kind"] == "res_bankret"]
    assert len(e) == 1
    return e[0]


def make(dst, extra_src, entries):
    dst.mkdir(parents=True, exist_ok=False)
    (dst / "predict.py").write_text((R5 / "predict.py").read_text() + extra_src)
    m = json.loads((R5 / "model.json").read_text())
    m["structure"].extend(entries)
    (dst / "model.json").write_text(json.dumps(m))


meta = []
a = OUT / "r7_qstart"
make(a, QSTART_SRC, [dict(QSTART)])
meta.append({"out": str(a.relative_to(ROOT)), "base": str(R5.relative_to(ROOT)), "base_sha": folder_sha(R5),
             "out_sha": folder_sha(a)})
b = OUT / "r8_bankret_onA"
make(b, QSTART_SRC + bankret_src(), [dict(QSTART), bankret_entry()])
meta.append({"out": str(b.relative_to(ROOT)), "base": str(a.relative_to(ROOT)), "base_sha": folder_sha(a),
             "out_sha": folder_sha(b)})
c = OUT / "r8_bankret_alone"
c.mkdir(parents=True, exist_ok=False)
for f in ("predict.py", "model.json"):
    shutil.copyfile(BR / f, c / f)
meta.append({"out": str(c.relative_to(ROOT)), "base": str(R5.relative_to(ROOT)), "base_sha": folder_sha(R5),
             "out_sha": folder_sha(c), "copy_of": str(BR.relative_to(ROOT)), "copy_sha": folder_sha(BR)})
(Path(__file__).with_name("r7_build_meta.json")).write_text(json.dumps(meta, indent=1))
sys.stdout.write(json.dumps(meta, indent=1) + "\n")
