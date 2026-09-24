"""Best-known public-compatible artifact per system (plan §10.1: the latest public upload is not the best known).

  .venv/bin/python src/best_known.py        # -> models/best_known.json, models/release/best_public/<sys>/
Per system: best public score so far (public phase, scored ok), the ZIP and folder hash that earned it, and the
latest public score. The best folder is extracted from the scored ZIP itself and its hash re-verified, so the
release folder is byte-identical to what the portal scored (final-eligible by construction). Every local release
folder is also checked against the hash of the ZIP built from it (preservation check).
"""
import io
import json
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


def version_of(built):
    if built.get("persistence"):
        return "T3 persistence"
    return Path(built["source"]).name


def arch_of(built, system):
    if built.get("persistence"):
        return "persistence"
    m = json.loads((ROOT / built["source"] / system / "model.json").read_text())
    return "per_control" if m.get("mode") == "per_control" else "corridor"


def main():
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

    if OUT.exists():
        shutil.rmtree(OUT)
    registry = {}
    for s in SYSTEMS:
        h = hist[s]
        best = max(h, key=lambda x: (x["score"], -h.index(x)))      # ties -> the earlier (incumbent) upload
        latest = h[-1]
        with zipfile.ZipFile(io.BytesIO((ROOT / "subs" / "zips" / best["zip"]).read_bytes())) as zf:
            files = sorted((n[len(s) + 1:], zf.read(n)) for n in zf.namelist() if n.startswith(f"{s}/") and not n.endswith("/"))
        if folder_sha(files) != best["folder_sha"]:
            raise SystemExit(f"{s}: folder in {best['zip']} does not match the scored hash")
        d = OUT / s
        d.mkdir(parents=True)
        for rel, data in files:
            (d / rel).write_bytes(data)
        assert folder_sha(folder_files(d)) == best["folder_sha"]
        registry[s] = {"best_score": best["score"], "best_version": best["version"], "best_arch": best["arch"],
                       "best_zip": best["zip"], "best_receipt": best["receipt"], "best_folder_sha": best["folder_sha"],
                       "latest_score": latest["score"], "latest_version": latest["version"], "latest_zip": latest["zip"],
                       "history": [{k: x[k] for k in ("version", "arch", "score", "zip", "receipt")} for x in h]}
    (ROOT / "models" / "best_known.json").write_text(json.dumps(registry, indent=1))
    print(f"preservation: {len(preserved)} release folders re-hashed, all identical to their scored/built hashes")
    print(f"{'system':17s} {'best':>7s} {'version':15s} {'latest':>7s} {'latest ver':15s}")
    for s, r in registry.items():
        print(f"{s:17s} {r['best_score']:7.4f} {r['best_version'] + ' (' + r['best_arch'][:4] + ')':15s} "
              f"{r['latest_score']:7.4f} {r['latest_version']:15s}")


if __name__ == "__main__":
    main()
