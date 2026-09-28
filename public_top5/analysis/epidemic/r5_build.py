"""Build R5/R6 epidemic candidates (copy + edit; never touches any base). Metadata -> r5_build_meta.json (this folder).
  r5_s0c0         : R4 + reset S0 keyed to the initial case reading (hv2s0 layer; slope -0.05 per 100 cases, cref 175)
  r6_d825_onA     : r5_s0c0 + hospital admission lag d 8 -> 8.25 (fractional hv2 lag)
  r6_d825_alone   : R4 + d 8 -> 8.25
"""
import json, shutil, sys
from pathlib import Path
ROOT = Path("<repo>")
R4 = ROOT / "models/release/top5/R4/epidemic"
OUT = ROOT / "models/release/top5/cand5/epidemic"
sys.path.insert(0, str(ROOT / "public_top5/tools"))
from mkvariant import folder_sha  # noqa: E402

MARK = "# ---- R4 epidemic lane: reset susceptible fraction keyed to the initial case reading ----"
S0_SRC = "\n\n\n" + MARK + (ROOT / "models/release/top5/cand4/epidemic/r4_s0c0/predict.py").read_text().split(MARK)[1]


def copy(src, dst):
    dst.mkdir(parents=True, exist_ok=False)
    for f in ("predict.py", "model.json"):
        shutil.copy2(src / f, dst / f)
        (dst / f).chmod(0o644)


def edit(d, fn):
    m = json.loads((d / "model.json").read_text())
    fn(m)
    (d / "model.json").write_text(json.dumps(m))


def s0(m):
    st = m["structure"][0]
    assert st["kind"] == "epidemic_seirs_hv2"
    st.update(kind="epidemic_seirs_hv2s0", s0_slope=-0.05, s0_cref=175.0)


def d825(m):
    assert m["structure"][0]["d"] == 8
    m["structure"][0]["d"] = 8.25


meta = []
A = OUT / "r5_s0c0"
copy(R4, A); edit(A, s0)
(A / "predict.py").write_text((A / "predict.py").read_text() + S0_SRC)
meta.append({"out": str(A.relative_to(ROOT)), "base": str(R4.relative_to(ROOT)), "base_sha": folder_sha(R4), "out_sha": folder_sha(A)})
B1 = OUT / "r6_d825_onA"
copy(A, B1); edit(B1, d825)
meta.append({"out": str(B1.relative_to(ROOT)), "base": str(A.relative_to(ROOT)), "base_sha": folder_sha(A), "out_sha": folder_sha(B1)})
B2 = OUT / "r6_d825_alone"
copy(R4, B2); edit(B2, d825)
meta.append({"out": str(B2.relative_to(ROOT)), "base": str(R4.relative_to(ROOT)), "base_sha": folder_sha(R4), "out_sha": folder_sha(B2)})
(ROOT / "public_top5/analysis/epidemic/r5_build_meta.json").write_text(json.dumps(meta, indent=1))
sys.stdout.write(json.dumps(meta, indent=1) + "\n")
