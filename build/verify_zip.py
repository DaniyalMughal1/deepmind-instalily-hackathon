"""Static checks on a built submission ZIP before it is uploaded (complements build/harness.py, which runs it).

  python build/verify_zip.py subs/zips/PUBLIC_0924_2130_ab12cd34.zip [--expect epidemic,power_grid,ad_auction]

  * the ZIP bytes hash to the ledger's built record; each folder hashes to the recorded folder hash
  * each folder is byte-identical to the source folder it was built from
  * layout: only exact system-ID root folders, each with predict.py at its top; no junk, dotfiles, absolute or
    parent paths, symlinks, nested archives; size limits (30 MiB zipped, 300 MiB expanded)
  * no credential values (gateway key, portal credential, Gemma key) and no Google API key pattern in any file
  * predict.py static scan: no pickle / sklearn / network / subprocess use, no file writes, no print
Credential values are never printed.
"""
import argparse
import hashlib
import io
import re
import stat
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "build"))
import ledger  # noqa: E402
from kitmeta import SYSTEMS  # noqa: E402
from make import JUNK_NAMES, MIB, folder_files, folder_sha  # noqa: E402

FORBIDDEN = [r"\bimport\s+pickle\b", r"\bpickle\.", r"\bsklearn\b", r"\bjoblib\b", r"\bsocket\b", r"\burllib\b",
             r"\brequests\b", r"\bhttp\.client\b", r"\bsubprocess\b", r"\bos\.system\b", r"\bprint\(",
             r"open\([^)]*['\"][wa]", r"\.write_text\(", r"\.write_bytes\(", r"allow_pickle\s*=\s*True",
             r"np\.NaN\b", r"np\.float_\b"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("--expect", help="comma-separated system IDs that must be exactly the ZIP's folders")
    args = ap.parse_args()
    path = Path(args.zip)
    blob = path.read_bytes()
    problems = []
    built = ledger.built(path.name)
    if hashlib.sha256(blob).hexdigest() != built["zip_sha"]:
        problems.append("zip sha differs from the ledger's built record")
    if len(blob) > 30 * MIB:
        problems.append("zip > 30 MiB")
    from gw import secret_values
    needles = [n.encode() for n in secret_values() if n]
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        if zf.testzip() is not None:
            problems.append("corrupt member (CRC)")
        infos = zf.infolist()
        expanded = sum(i.file_size for i in infos)
        if expanded > 300 * MIB:
            problems.append("expanded > 300 MiB")
        folders = {}
        for i in infos:
            name = i.filename
            parts = name.split("/")
            if name.startswith("/") or ".." in parts or "\\" in name:
                problems.append(f"unsafe path {name}")
            if any(p in JUNK_NAMES or p.startswith(".") for p in parts):
                problems.append(f"junk entry {name}")
            if stat.S_ISLNK(i.external_attr >> 16):
                problems.append(f"symlink {name}")
            if name.lower().endswith((".zip", ".pkl", ".pickle", ".pyc", ".joblib")):
                problems.append(f"forbidden file type {name}")
            if name.endswith("/"):
                continue
            if len(parts) < 2 or parts[0] not in SYSTEMS:
                problems.append(f"root entry not inside a system-ID folder: {name}")
                continue
            data = zf.read(i)
            folders.setdefault(parts[0], []).append(("/".join(parts[1:]), data))
            if any(n in data for n in needles) or b"AIza" in data:
                problems.append(f"possible credential in {name}")
    systems = sorted(folders)
    if args.expect and systems != sorted(args.expect.split(",")):
        problems.append(f"folders {systems} != expected {sorted(args.expect.split(','))}")
    if sorted(built["folders"]) != systems:
        problems.append(f"folders {systems} != ledger record {sorted(built['folders'])}")
    for s in systems:
        files = sorted(folders[s])
        names = [r for r, _ in files]
        if "predict.py" not in names:
            problems.append(f"{s}: no predict.py at folder top")
        if folder_sha(files) != built["folders"].get(s):
            problems.append(f"{s}: folder hash differs from the ledger's built record")
        src = ROOT / built["source"] / s if built.get("source") else None
        if src is not None and folder_files(src) != files:
            problems.append(f"{s}: not byte-identical to its source folder {built['source']}/{s}")
        code = dict(files).get("predict.py", b"").decode("utf-8", "replace")
        for pat in FORBIDDEN:
            if re.search(pat, code):
                problems.append(f"{s}: predict.py matches forbidden pattern {pat}")
        print(f"  {s:17s} files={names} folder_sha={folder_sha(files)}")
    print(f"  zip_sha256={hashlib.sha256(blob).hexdigest()} size={len(blob)} bytes expanded={expanded} bytes")
    if problems:
        for p in problems:
            print("  PROBLEM:", p)
        print("VERIFY FAIL")
        sys.exit(1)
    print("VERIFY PASS")


if __name__ == "__main__":
    main()
