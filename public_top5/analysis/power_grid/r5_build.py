"""R5/R6 power_grid candidate builder (never modifies a base; refuses existing outputs; no variants/ metadata).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_build.py FREQ_PARAMS.json
Builds under models/release/top5/cand5/power_grid/:
  r5_freq_ll       R4 + pg_freq_ll (frequency law driven by the pg_load_pd load)             [A]
  r6_d0cap16_onA   r5_freq_ll + renewable cap a=0.16 at dispatch 0 (a=0.10 gated op kept)    [B on A]
  r6_d0cap16_alone R4 + the same renewable edit                                              [B alone]
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

HERE = Path(__file__).resolve().parent
R4 = ROOT / "models/release/top5/R4/power_grid"
OUT = ROOT / "models/release/top5/cand5/power_grid"
LAYER = (HERE / "r5_pg_freq_ll_layer.py.txt").read_text()
D0CAP = [{"obs": "renewable_share", "type": "cap_linear", "control": "interconnector", "ref": 1.0, "a": 0.12, "k": 0.36,
          "gate": {"control": "reserve_dispatch", "lo": 0.5, "hi": 1000000000.0, "ref": 0.0}},
         {"obs": "renewable_share", "type": "cap_linear", "control": "interconnector", "ref": 1.0, "a": 0.16, "k": 0.36,
          "gate": {"control": "reserve_dispatch", "lo": -1000000000.0, "hi": 0.4999999, "ref": 0.0}}]


def build(src, name, freq=None, d0cap=False):
    dst = OUT / name
    if dst.exists():
        sys.exit(f"refusing: {dst} exists")
    dst.mkdir(parents=True)
    for f in ("predict.py", "model.json"):
        shutil.copy2(src / f, dst / f)
        (dst / f).chmod(0o644)
    model = json.loads((dst / "model.json").read_text())
    if freq is not None:
        (dst / "predict.py").write_text((dst / "predict.py").read_text() + LAYER)
        model["structure"].append(freq)
    if d0cap:
        assert model["structure"][1]["kind"] == "pub_knob" and model["structure"][1]["ops"][0]["a"] == 0.12
        model["structure"][1]["ops"] = json.loads(json.dumps(D0CAP))
    (dst / "model.json").write_text(json.dumps(model))
    return {"name": name, "base": str(src.relative_to(ROOT)), "base_sha": folder_sha(src), "sha": folder_sha(dst)}


freq = json.loads(Path(sys.argv[1]).read_text())
meta = [build(R4, "r5_freq_ll", freq=freq),
        build(OUT / "r5_freq_ll", "r6_d0cap16_onA", d0cap=True),
        build(R4, "r6_d0cap16_alone", d0cap=True)]
(HERE / "r5_build_meta.json").write_text(json.dumps(meta, indent=1))
sys.stdout.write(json.dumps(meta, indent=1) + "\n")
