"""Build a deterministic submission ZIP and record it in subs/ledger.jsonl.

  python build/make.py --persistence --phase public            # T3 baseline, all 10
  python build/make.py --source models/release/rc1 --phase final --systems power_grid,traffic

Checks before writing anything:
  * folder names are exact system IDs, each with predict.py at its top
  * no junk (__MACOSX, .DS_Store, __pycache__, *.pyc, dotfiles, symlinks) and no secrets
  * size limits (30 MiB zipped / 300 MiB expanded; we warn at 20 / 50)
  * a free slot on the upload day (Toronto; today, or --for-date when pre-building) for EVERY included system
    (acceptance is all-or-nothing)
  * final phase: every folder hash must already have scored as expected in public AND be the best-known
    public folder for its system (models/best_known.json), unless --allow-non-best is passed
"""
import argparse
import hashlib
import io
import json
import os
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from kitmeta import SYSTEMS  # noqa: E402
import ledger  # noqa: E402

TORONTO = ZoneInfo("America/Toronto")
JUNK_NAMES = {"__MACOSX", ".DS_Store", "__pycache__", "venv", "site-packages"}  # rules: no virtual environments
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
MIB = 1024 * 1024


def folder_files(folder):
    files = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder)
        if any(part in JUNK_NAMES or part.startswith(".") for part in rel.parts):
            continue
        if path.is_symlink():
            raise ValueError(f"symlink not allowed: {path}")
        if path.is_file() and path.suffix != ".pyc":
            files.append((rel.as_posix(), path.read_bytes()))
    return files


def folder_sha(files):
    h = hashlib.sha256()
    for rel, data in files:
        h.update(rel.encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def secret_scan(files):
    from gw import secret_values  # env vars + ~/.groundtruth.env (gateway key, portal credential, Gemma key)
    needles = [n.encode() for n in secret_values()]
    for rel, data in files:
        if any(n in data for n in needles) or b"AIza" in data:
            raise ValueError(f"possible credential in {rel}")


def gather(args):
    systems = args.systems.split(",") if args.systems else list(SYSTEMS)
    unknown = [s for s in systems if s not in SYSTEMS]
    if unknown:
        raise ValueError(f"unknown system IDs: {unknown}")
    folders = {}
    for system in systems:
        if args.persistence:
            files = [("predict.py", (ROOT / "runtime" / "persistence_predict.py").read_bytes())]
        else:
            src = Path(args.source) / system
            if not (src / "predict.py").is_file():
                raise ValueError(f"{src}/predict.py missing")
            files = folder_files(src)
        secret_scan(files)
        folders[system] = files
    return folders


def build_zip(folders):
    buf = io.BytesIO()
    expanded = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for system in sorted(folders):
            for rel, data in folders[system]:
                info = zipfile.ZipInfo(f"{system}/{rel}", date_time=FIXED_TIME)
                info.external_attr = 0o644 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(info, data)
                expanded += len(data)
    blob = buf.getvalue()
    if len(blob) > 30 * MIB or expanded > 300 * MIB:
        raise ValueError(f"size limit exceeded: zip={len(blob)/MIB:.1f} MiB expanded={expanded/MIB:.1f} MiB")
    if len(blob) > 20 * MIB or expanded > 50 * MIB:
        print(f"WARNING: large submission zip={len(blob)/MIB:.1f} MiB expanded={expanded/MIB:.1f} MiB")
    return blob


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--persistence", action="store_true")
    src.add_argument("--source", help="directory containing <system>/predict.py folders")
    ap.add_argument("--phase", choices=["public", "final"], required=True)
    ap.add_argument("--systems", help="comma-separated subset (default: all 10)")
    ap.add_argument("--note", default="")
    ap.add_argument("--force-slots", action="store_true", help="skip the slot check (not recommended)")
    ap.add_argument("--allow-non-best", action="store_true", help="final: allow a public-ok folder that is not best-known")
    ap.add_argument("--for-date", help="Toronto upload date YYYY-MM-DD when pre-building (slot check runs for that day)")
    args = ap.parse_args()

    folders = gather(args)
    hashes = {s: folder_sha(files) for s, files in folders.items()}
    now = datetime.now(TORONTO)

    upload_day = args.for_date or now.date().isoformat()
    if upload_day < now.date().isoformat():
        raise SystemExit(f"REFUSED: --for-date {upload_day} is in the past")
    if not args.force_slots:
        used = ledger.slots_used(upload_day)
        full = [s for s in folders if used.get(s, 0) >= 3]
        if full:
            raise SystemExit(f"REFUSED: no slot left on {upload_day} for {full}; the whole ZIP would be declined")
    if args.phase == "final":
        ok = ledger.public_ok_hashes()
        bad = [s for s, h in hashes.items() if h not in ok.get(s, set())]
        if bad:
            raise SystemExit(f"REFUSED: folders not yet scored-as-expected in public: {bad}")
        best = json.loads((ROOT / "models" / "best_known.json").read_text())
        notbest = [s for s, h in hashes.items() if h != best[s]["best_folder_sha"]]
        if notbest and not args.allow_non_best:
            raise SystemExit(f"REFUSED: not the best-known public folder for {notbest} "
                             "(build from models/release/best_public, or pass --allow-non-best deliberately)")

    blob = build_zip(folders)
    zip_sha = hashlib.sha256(blob).hexdigest()
    name = f"{args.phase.upper()}_{now:%m%d_%H%M}_{zip_sha[:8]}.zip"
    out = ROOT / "subs" / "zips" / name
    out.write_bytes(blob)
    ledger.append({
        "event": "built", "zip": name, "zip_sha": zip_sha, "phase": args.phase,
        "folders": hashes, "persistence": args.persistence, "source": args.source,
        "note": args.note, "for_date": upload_day,
    })
    print(f"built {out.relative_to(ROOT)}  ({len(blob)} bytes, {len(folders)} systems)")
    for s in sorted(hashes):
        print(f"  {s:17s} {hashes[s][:12]}")


if __name__ == "__main__":
    main()
