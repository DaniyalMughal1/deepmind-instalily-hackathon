"""Best-known public-compatible artifact per system (plan §10.1: the latest public upload is not the best known).

  .venv/bin/python src/best_known.py            # update after new public scores (writes only what changed)
  .venv/bin/python src/best_known.py --verify   # read-only: registry, folders and hashes all consistent
Per system: the best-known public model, i.e. walking the scored history in upload order, a later upload replaces
the current best only if it beats the current best's public score by >= REPLACE_MARGIN (plan §7 / §10.1: 0.005);
plus the ZIP and folder hash that earned it, and the latest public score. The best folder is extracted from the scored ZIP itself and its hash re-verified, so the
release folder is byte-identical to what the portal scored (final-eligible by construction). Every local release
folder is also checked against the hash of the ZIP built from it (preservation check).
Locking: a best_public folder that already matches its best hash is never rewritten; files are made read-only
(0444), and ledger.guard_release_dir refuses to delete models/release/best_public.
"""
import argparse
import io
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "build"))
import ledger  # noqa: E402
from kitmeta import SYSTEMS  # noqa: E402
from make import folder_files, folder_sha  # noqa: E402

OUT = ROOT / "models" / "release" / "best_public"
REPLACE_MARGIN = 0.005       # fixed public replacement threshold; do not tune


def version_of(built):
    if built.get("persistence"):
        return "T3 persistence"
    return Path(built["source"]).name


def arch_of(built, system):
    if built.get("persistence"):
        return "persistence"
    m = json.loads((ROOT / built["source"] / system / "model.json").read_text())
    return "per_control" if m.get("mode") == "per_control" else "corridor"


def lock(paths, writable):
    for f in paths:
        os.chmod(f, 0o644 if writable else 0o444)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="read-only consistency check")
    args = ap.parse_args()
    events = ledger.read()
    built = {r["zip"]: r for r in events if r["event"] == "built"}
    hist = {s: [] for s in SYSTEMS}
    for r in events:
        if r["event"] == "scored" and r["phase"] == "public" and r.get("ok"):
            b = built[r["zip"]]
            hist[r["system"]].append({"zip": r["zip"], "version": version_of(b), "arch": arch_of(b, r["system"]),
                                      "score": r["score"], "folder_sha": r["folder_sha"], "receipt": r.get("receipt"),
                                      "ts": r["ts"]})
    # preservation: each release folder still hashes to what was zipped from it
    preserved = {}
    for b in built.values():
        if b.get("persistence") or not b.get("source"):
            continue
        for s, h in b["folders"].items():
            now = folder_sha(folder_files(ROOT / b["source"] / s))
            preserved[f"{b['source']}/{s}"] = preserved.get(f"{b['source']}/{s}", True) and now == h
    bad = [k for k, ok in preserved.items() if not ok]
    if bad:
        raise SystemExit(f"PRESERVATION FAILURE: release folders changed since they were zipped: {bad}")

    registry, problems, written = {}, [], []
    for s in SYSTEMS:
        h = hist[s]
        best = h[0]
        for x in h[1:]:                                              # incumbent kept unless beaten by the margin
            if x["score"] >= best["score"] + REPLACE_MARGIN - 1e-12:
                best = x
        latest = h[-1]
        with zipfile.ZipFile(io.BytesIO((ROOT / "subs" / "zips" / best["zip"]).read_bytes())) as zf:
            files = sorted((n[len(s) + 1:], zf.read(n)) for n in zf.namelist() if n.startswith(f"{s}/") and not n.endswith("/"))
        if folder_sha(files) != best["folder_sha"]:
            raise SystemExit(f"{s}: folder in {best['zip']} does not match the scored hash")
        d = OUT / s
        if not (d.is_dir() and folder_sha(folder_files(d)) == best["folder_sha"] and folder_files(d) == files):
            if args.verify:
                problems.append(f"{s}: best_public folder missing or not byte-identical to {best['zip']}")
            else:
                if d.exists():
                    lock([f for f in d.rglob("*") if f.is_file()], writable=True)
                    shutil.rmtree(d)
                d.mkdir(parents=True)
                for rel, data in files:
                    (d / rel).write_bytes(data)
                written.append(s)
        if d.is_dir():
            if folder_sha(folder_files(d)) != best["folder_sha"]:
                problems.append(f"{s}: best_public hash mismatch after write")
            if not args.verify:
                lock([f for f in d.rglob("*") if f.is_file() and "__pycache__" not in f.parts], writable=False)
        registry[s] = {"best_score": best["score"], "best_version": best["version"], "best_arch": best["arch"],
                       "best_zip": best["zip"], "best_receipt": best["receipt"], "best_folder_sha": best["folder_sha"],
                       "latest_score": latest["score"], "latest_version": latest["version"], "latest_zip": latest["zip"],
                       "history": [{k: x[k] for k in ("version", "arch", "score", "zip", "receipt")} for x in h]}
    reg_path = ROOT / "models" / "best_known.json"
    text = json.dumps(registry, indent=1)
    if args.verify:
        if not reg_path.exists() or reg_path.read_text() != text:
            problems.append("models/best_known.json differs from what the ledger implies")
    elif not reg_path.exists() or reg_path.read_text() != text:
        if reg_path.exists():
            lock([reg_path], writable=True)
        reg_path.write_text(text)
    if not args.verify:
        lock([reg_path], writable=False)
    print(f"preservation: {len(preserved)} release folders re-hashed, all identical to their scored/built hashes")
    print(f"best_public folders rewritten: {written or 'none'}")
    print(f"{'system':17s} {'best':>7s} {'version':15s} {'latest':>7s} {'latest ver':15s}")
    for s, r in registry.items():
        print(f"{s:17s} {r['best_score']:7.4f} {r['best_version'] + ' (' + r['best_arch'][:4] + ')':15s} "
              f"{r['latest_score']:7.4f} {r['latest_version']:15s}")
    if problems:
        for p in problems:
            print("PROBLEM:", p)
        raise SystemExit("BEST-KNOWN VERIFY FAIL")
    print("BEST-KNOWN", "VERIFY PASS" if args.verify else "UPDATED + LOCKED")


if __name__ == "__main__":
    main()
