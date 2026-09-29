"""Build R8 B = frequency-law blend weight w 0.5 -> 1.0 (pg_freq_ll, R5 layer) on A and alone (JSON-only; predict.py
byte copy of the base). Writes new folders models/release/top5/cand7/power_grid/r8_fw100_{onA,alone}.

  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r8_build_fw.py
"""
import json
import shutil
from pathlib import Path

from r7_build import ROOT, OUT, sha_folder

SRC = {"r8_fw100_onA": OUT / "r7_d0a14_cap08", "r8_fw100_alone": ROOT / "models/release/top5/R6/power_grid"}
meta = []
for name, base in SRC.items():
    m = json.loads((base / "model.json").read_text())
    i = [k for k, s in enumerate(m["structure"]) if s["kind"] == "pg_freq_ll"][0]
    m["structure"][i]["w"] = 1.0
    m["note_top5"] = f"R8 B: {base.name} + pg_freq_ll blend weight w 0.5 -> 1.0 (full frequency law)"
    d = OUT / name
    assert not d.exists(), d
    d.mkdir(parents=True)
    shutil.copyfile(base / "predict.py", d / "predict.py")
    (d / "model.json").write_text(json.dumps(m))
    meta.append({"name": name, "base": str(base.relative_to(ROOT)), "base_sha": sha_folder(base), "sha": sha_folder(d)})
(ROOT / "public_top5/analysis/power_grid/r8_build_fw_meta.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta, indent=1))
