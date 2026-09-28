"""R6 power_grid candidate builder (new folders only; refuses existing outputs; no variants/ metadata).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6_build.py NAME BASE_FOLDER \
      [--freq PARAMS.json --w W] [--cap08]
--freq appends the pg_freq_ll layer (r5_pg_freq_ll_layer.py.txt) with blend weight W; --cap08 sets the gated
(reserve_dispatch >= 0.5) renewable cap op (structure.2.ops.0.a) 0.10 -> 0.08 (dispatch-0 rows keep a=0.12).
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = ROOT / "models/release/top5/cand5/power_grid"
ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("base")
ap.add_argument("--freq")
ap.add_argument("--w", type=float, default=1.0)
ap.add_argument("--cap08", action="store_true")
a = ap.parse_args()
assert a.name.startswith(("r5_", "r6_"))
src, dst = ROOT / a.base, OUT / a.name
if dst.exists():
    sys.exit(f"refusing: {dst} exists")
dst.mkdir(parents=True)
for f in ("predict.py", "model.json"):
    shutil.copy2(src / f, dst / f)
    (dst / f).chmod(0o644)
model = json.loads((dst / "model.json").read_text())
edits = []
if a.freq:
    (dst / "predict.py").write_text((dst / "predict.py").read_text() + (HERE / "r5_pg_freq_ll_layer.py.txt").read_text())
    fr = json.loads(Path(a.freq).read_text())
    if a.w < 1.0:
        fr["w"] = a.w
    model["structure"].append(fr)
    edits.append(f"append pg_freq_ll w={a.w}")
if a.cap08:
    op = model["structure"][2]["ops"][0]
    assert model["structure"][2]["kind"] == "pub_knob" and op["a"] == 0.1 and op["gate"]["lo"] == 0.5
    op["a"] = 0.08
    edits.append("structure.2.ops.0.a 0.10 -> 0.08")
(dst / "model.json").write_text(json.dumps(model))
meta_p = HERE / "r6_build_meta.json"
meta = json.loads(meta_p.read_text()) if meta_p.exists() else []
row = {"name": a.name, "base": a.base, "base_sha": folder_sha(src), "sha": folder_sha(dst), "edits": edits}
meta.append(row)
meta_p.write_text(json.dumps(meta, indent=1))
sys.stdout.write(json.dumps(row) + "\n")
