"""Build the R7/R8 power_grid candidates (PUBLIC_TOP5_PUSH lane). JSON-only edits of the R6 public-max model;
predict.py is a byte copy of R6 (no new code). Writes only new folders under models/release/top5/cand7/power_grid/.

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r7_build.py

Edits (structure indices of R6 model.json):
  [1] pub_knob cap_linear renewable_share <= a + 0.36*ic on ALL rows (R2 a=0.12). Rows with reserve_dispatch >= 0.5
      are further capped by [2] (R3 gated a=0.10), so [1].a only binds on dispatch-0 rows (dispatch < 0.5).
  d0a14 : [1].a 0.12 -> 0.14 (dispatch-0 line; local settled truth: chg .19 -> a~0.162 (W2 t1341-1420),
          chg 1.0 -> a~0.134-0.143 (E103L t848-861)).
  cap08 : [2].a 0.10 -> 0.08 (pre-built cand6 r7_cap08_onA edit, dispatch >= 0.5 rows).
  d0chg : dispatch-0 line keyed on charging_allowance: [1].a -> 0.16 plus a second op on [1] re-capping rows with
          charging_allowance >= 0.5 at the previous line (0.14 on A, 0.12 alone).
"""
import copy
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "models/release/top5/R6/power_grid"
OUT = ROOT / "models/release/top5/cand7/power_grid"


def sha_folder(d):
    h = hashlib.sha256()
    for p in sorted(Path(d).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(d).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def chg_op(a):
    return {"obs": "renewable_share", "type": "cap_linear", "control": "interconnector", "ref": 1.0, "a": a, "k": 0.36,
            "gate": {"control": "charging_allowance", "lo": 0.5, "hi": 1e9, "ref": 1.0}}


def build(name, edits, note):
    m = json.loads((BASE / "model.json").read_text())
    for e in edits:
        e(m)
    m["note_top5"] = note
    d = OUT / name
    assert not d.exists(), d
    d.mkdir(parents=True)
    shutil.copyfile(BASE / "predict.py", d / "predict.py")
    (d / "model.json").write_text(json.dumps(m))
    return {"name": name, "base": str(BASE.relative_to(ROOT)), "base_sha": sha_folder(BASE), "sha": sha_folder(d), "note": note}


def s1a(a):
    def f(m):
        m["structure"][1]["ops"][0]["a"] = a
    return f


def s2a(a):
    def f(m):
        m["structure"][2]["ops"][0]["a"] = a
    return f


def add1(op):
    def f(m):
        m["structure"][1]["ops"].append(copy.deepcopy(op))
    return f


if __name__ == "__main__":
    meta = [
        build("r7_d0a14_cap08", [s1a(0.14), s2a(0.08)], "R7 A: R6 + dispatch-0 renewable line a 0.12->0.14 + gated (dispatch>=0.5) cap a 0.10->0.08"),
        build("r7_d0a14", [s1a(0.14)], "R7 A-alt: R6 + dispatch-0 renewable line a 0.12->0.14 only"),
        build("r8_d0chg_onA", [s1a(0.16), add1(chg_op(0.14)), s2a(0.08)],
              "R8 B on A: dispatch-0 line a=0.16 where charging<0.5, 0.14 where charging>=0.5; gated cap a 0.08"),
        build("r8_d0chg_alone", [s1a(0.16), add1(chg_op(0.12))],
              "R8 B alone on R6: dispatch-0 line a=0.16 where charging<0.5, 0.12 (R6) where charging>=0.5"),
    ]
    (ROOT / "public_top5/analysis/power_grid/r7_build_meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))
