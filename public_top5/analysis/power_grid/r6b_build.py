"""R6/R7 power_grid (lane r6b) candidate builder: new folders under models/release/top5/cand6/power_grid only; refuses
existing outputs; never touches the base.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6b_build.py NAME BASE [--govlag] [--cap08]
--govlag appends the pg_govlag_ren layer (r6b_pg_govlag_layer.py.txt; tau 5.973, k 0.0613, f0 50.0, d_max 150) at the
end of the structure chain; --cap08 sets the gated renewable cap op (structure.2.ops.0.a) 0.10 -> 0.08.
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
OUT = ROOT / "models/release/top5/cand6/power_grid"
GOVLAG = {"kind": "pg_govlag_ren", "f0": 50.0, "tau": 5.973, "k": 0.0613, "d_max": 150.0, "lo": 0.0, "hi": 1.0}
ap = argparse.ArgumentParser()
ap.add_argument("name")
ap.add_argument("base")
ap.add_argument("--govlag", action="store_true")
ap.add_argument("--cap08", action="store_true")
a = ap.parse_args()
assert a.name.startswith(("r6_", "r7_"))
src, dst = ROOT / a.base, OUT / a.name
if dst.exists():
    sys.exit(f"refusing: {dst} exists")
dst.mkdir(parents=True)
for f in ("predict.py", "model.json"):
    shutil.copy2(src / f, dst / f)
    (dst / f).chmod(0o644)
model = json.loads((dst / "model.json").read_text())
edits = []
if a.govlag:
    code = (dst / "predict.py").read_text()
    assert "_pg_govlag_ren" not in code
    (dst / "predict.py").write_text(code + (HERE / "r6b_pg_govlag_layer.py.txt").read_text())
    model["structure"].append(dict(GOVLAG))
    edits.append("append pg_govlag_ren tau 5.973 k 0.0613 f0 50")
if a.cap08:
    op = model["structure"][2]["ops"][0]
    assert op["type"] == "cap_linear" and op["gate"]["control"] == "reserve_dispatch" and abs(op["a"] - 0.10) < 1e-12
    op["a"] = 0.08
    edits.append("structure.2.ops.0.a 0.10 -> 0.08")
if edits:
    (dst / "model.json").write_text(json.dumps(model))
meta = {"name": a.name, "base": a.base, "base_sha": folder_sha(src), "sha": folder_sha(dst), "edits": edits}
sys.stdout.write(json.dumps(meta) + "\n")
