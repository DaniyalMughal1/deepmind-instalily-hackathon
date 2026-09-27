"""Build one PUBLIC_TOP5 variant folder from a scored base folder (never modifies the base).

  python public_top5/tools/mkvariant.py --base models/release/st4/hospital_queue \
      --out models/release/top5/R1/hospital_queue [--knob '{"ops":[...]}'] [--set structure.0.d=8] \
      [--alt models/release/l1v0/wildlife[:alt2]] [--note "..."]

--set PATH=VALUE edits model.json (dotted path; integer segments index lists; VALUE parsed as JSON).
--knob appends the pub_knob layer source to predict.py (once) and a {"kind": "pub_knob", ...} entry to the
model.json structure chain (a dict structure is wrapped in a list). --alt copies predict.py + model.json of another
model into <out>/<name>/ (default name "alt"; repeatable, e.g. --alt path:alt2) for blend_alt ops (op "alt_dir"). Metadata goes to public_top5/variants/<round>__<system>.json (outside the ZIP).
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAYER_SRC = (Path(__file__).with_name("pub_knob_layer.py")).read_text()
MARK = "PUBLIC_TOP5_PUSH knob layer (pub_knob)"
# Older single-layer runtimes (reservoir) only accept a dict structure; this override accepts the list form.
LIST_STRUCTURE = '''

def structure(model, actions, initial, out):
    st = model.get("structure")
    if not st:
        return out
    n = len(actions)
    for layer in (st if isinstance(st, list) else [st]):
        try:
            new = _LAYERS[layer["kind"]](layer, actions, initial or {}, dict(out))
            if all(len(v) == n and np.all(np.isfinite(v)) for v in new.values()):
                out = new
        except Exception:
            pass
    return out
'''
SKIP = {"__pycache__", ".DS_Store"}
JUNK = {"__MACOSX", ".DS_Store", "__pycache__", "venv", "site-packages"}


def folder_sha(d):
    """Same algorithm as build/make.py folder_files + folder_sha (the ledger's folder hash)."""
    h = hashlib.sha256()
    for path in sorted(d.rglob("*")):
        rel = path.relative_to(d)
        if any(part in JUNK or part.startswith(".") for part in rel.parts):
            continue
        if path.is_file() and path.suffix != ".pyc":
            h.update(rel.as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def set_path(obj, path, value):
    parts = path.split(".")
    cur = obj
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    last = parts[-1]
    if isinstance(cur, list):
        old = cur[int(last)]
        cur[int(last)] = value
    else:
        old = cur.get(last)
        cur[last] = value
    return old


def copy_model(src, dst):
    dst.mkdir(parents=True, exist_ok=False)
    for p in src.iterdir():
        if p.name in SKIP or p.name.startswith(".") or p.suffix == ".pyc":
            continue
        if p.is_dir():
            shutil.copytree(p, dst / p.name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".*"))
        else:
            shutil.copy2(p, dst / p.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--knob")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--alt", action="append", default=[])
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    base, out = ROOT / a.base, ROOT / a.out
    if out.exists():
        sys.exit(f"refusing: {out} exists")
    copy_model(base, out)
    for p in out.rglob("*"):
        if p.is_file():
            p.chmod(0o644)
    model = json.loads((out / "model.json").read_text())
    edits = []
    for s in a.set:
        path, val = s.split("=", 1)
        old = set_path(model, path, json.loads(val))
        edits.append({"path": path, "old": old, "new": json.loads(val)})
    knob = json.loads(a.knob) if a.knob else None
    if knob:
        src = (out / "predict.py").read_text()
        if MARK not in src:
            extra = LIST_STRUCTURE if 'st["kind"]](st, actions' in src else ""
            (out / "predict.py").write_text(src + LAYER_SRC + extra)
        st = model.get("structure")
        chain = [] if not st else (st if isinstance(st, list) else [st])
        chain.append(dict({"kind": "pub_knob"}, **knob))
        model["structure"] = chain
    (out / "model.json").write_text(json.dumps(model))
    for spec in a.alt:
        src, _, name = spec.partition(":")
        name = name or "alt"
        (out / name).mkdir()
        for f in ("predict.py", "model.json"):
            shutil.copy2(ROOT / src / f, out / name / f)
            (out / name / f).chmod(0o644)
    parts = Path(a.out).parts
    meta = {"out": a.out, "base": a.base, "base_sha": folder_sha(base), "out_sha": folder_sha(out),
            "set": edits, "knob": knob, "alt": a.alt, "note": a.note}
    mdir = ROOT / "public_top5" / "variants"
    mdir.mkdir(parents=True, exist_ok=True)
    (mdir / f"{parts[-2]}__{parts[-1]}.json").write_text(json.dumps(meta, indent=1))
    sys.stdout.write(json.dumps({"out": a.out, "out_sha": meta["out_sha"][:12], "set": edits,
                                 "knob_ops": len(knob["ops"]) if knob else 0}) + "\n")


if __name__ == "__main__":
    main()
