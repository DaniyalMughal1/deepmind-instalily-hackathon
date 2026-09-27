"""Build a PUBLIC_TOP5 candidate folder by manual copy of the public-max base + one appended layer (never edits the base).

  .venv/bin/python public_top5/analysis/ad_auction/build_cand.py --system ad_auction --name ad_pace_g075 \
      --layer-src public_top5/analysis/ad_auction/pacing_layer_src.py --entry '{"kind": "ad_pacing_throttle", ...}'

--entry-from-kind K copies the base structure entry of kind K as the template (then --entry keys override it).
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

BANNED = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--layer-src", required=True)
    ap.add_argument("--entry", required=True)
    ap.add_argument("--entry-from-kind")
    a = ap.parse_args()
    base = ROOT / "models" / "release" / "best_public" / a.system
    out = ROOT / "models" / "release" / "top5" / "cand" / a.system / a.name
    if out.exists():
        sys.exit(f"refusing: {out} exists")
    out.mkdir(parents=True)
    for f in ("predict.py", "model.json"):
        shutil.copyfile(base / f, out / f)
        (out / f).chmod(0o644)
    src = (out / "predict.py").read_text() + (ROOT / a.layer_src).read_text()
    bad = [b for b in BANNED if b in src]
    if bad:
        shutil.rmtree(out)
        sys.exit(f"refusing: banned tokens {bad}")
    (out / "predict.py").write_text(src)
    model = json.loads((out / "model.json").read_text())
    chain = model.get("structure") or []
    chain = chain if isinstance(chain, list) else [chain]
    entry = {}
    if a.entry_from_kind:
        entry = json.loads(json.dumps([e for e in chain if e.get("kind") == a.entry_from_kind][0]))
    for k, v in json.loads(a.entry).items():
        if isinstance(v, dict) and isinstance(entry.get(k), dict):
            entry[k] = dict(entry[k], **v)
        else:
            entry[k] = v
    chain.append(entry)
    model["structure"] = chain
    (out / "model.json").write_text(json.dumps(model))
    sys.stdout.write(json.dumps({"out": str(out.relative_to(ROOT)), "base_sha": folder_sha(base),
                                 "out_sha": folder_sha(out), "entry_kind": entry.get("kind")}) + "\n")


if __name__ == "__main__":
    main()
