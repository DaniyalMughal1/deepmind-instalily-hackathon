"""Build a PUBLIC_TOP5 R4 candidate: copy a base folder, append one layer source to predict.py (once) and one structure
entry to model.json. Never edits the base. Prints the folder sha (mkvariant.folder_sha).

  .venv/bin/python public_top5/analysis/ad_auction/r4_build.py --base models/release/top5/R3/ad_auction \
      --out models/release/top5/cand4/ad_auction/r4_ad_convfunnel --layer-src public_top5/analysis/ad_auction/r4_conv_layer_src.py \
      --entry-json /path/entry.json [--set structure.2.gamma=1.0]
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha, set_path  # noqa: E402

BANNED = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--layer-src")
    ap.add_argument("--entry-json")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--insert-at", type=int)
    a = ap.parse_args()
    base, out = ROOT / a.base, ROOT / a.out
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    if "cand4" not in out.parts or not out.name.startswith("r4_"):
        raise SystemExit("output must be models/release/top5/cand4/<system>/r4_*")
    out.mkdir(parents=True)
    for f in ("predict.py", "model.json"):
        shutil.copyfile(base / f, out / f)
    model = json.loads((out / "model.json").read_text())
    src = (out / "predict.py").read_text()
    if a.layer_src:
        layer = (ROOT / a.layer_src).read_text()
        src = src.rstrip("\n") + "\n" + layer
    if a.entry_json:
        entry = json.loads(Path(a.entry_json).read_text())
        st = model.get("structure")
        st = st if isinstance(st, list) else ([st] if st else [])
        if a.insert_at is None:
            st.append(entry)
        else:
            st.insert(a.insert_at, entry)
        model["structure"] = st
    for s in a.set:
        path, val = s.split("=", 1)
        set_path(model, path, json.loads(val))
    for bad in BANNED:
        if bad in src:
            raise SystemExit(f"banned token {bad!r} in predict.py")
    (out / "predict.py").write_text(src)
    (out / "model.json").write_text(json.dumps(model))
    sys.stdout.write(f"{out.relative_to(ROOT)} sha {folder_sha(out)}\n")


if __name__ == "__main__":
    main()
