"""Append-only submission ledger (subs/ledger.jsonl).

Events: built (by build/make.py), uploaded, scored. Record the last two by hand
right after each portal action:

  python src/ledger.py uploaded PUBLIC_0923_1330_ab12cd34.zip
  python src/ledger.py scored PUBLIC_0923_1330_ab12cd34.zip --system traffic --score 0.412 --ok
  python src/ledger.py status
"""
import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "subs" / "ledger.jsonl"
TORONTO = ZoneInfo("America/Toronto")


def read():
    if not LEDGER.exists():
        return []
    return [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]


def append(record):
    record = {"ts": datetime.now(TORONTO).isoformat(timespec="seconds"), **record}
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open("a") as f:
        f.write(json.dumps(record) + "\n")
        f.flush()
    return record


def built(zip_name):
    for r in reversed(read()):
        if r["event"] == "built" and r["zip"] == zip_name:
            return r
    raise KeyError(f"{zip_name} is not in the ledger as built")


def slots_used(day):
    """Accepted uploads per system on a Toronto calendar day (public + final share slots)."""
    used = {}
    for r in read():
        if r["event"] == "uploaded" and r["ts"][:10] == day:
            for s in r["systems"]:
                used[s] = used.get(s, 0) + 1
    return used


def guard_release_dir(path):
    """Refuse to overwrite a release folder that a built ZIP was made from (scored artifacts are write-once)."""
    path = Path(path).resolve()
    used = {(ROOT / r["source"]).resolve() for r in read() if r["event"] == "built" and r.get("source")}
    used.add((ROOT / "models" / "release" / "best_public").resolve())      # written only by src/best_known.py
    if any(path == u or u in path.parents for u in used):
        raise SystemExit(f"REFUSED: {path} was zipped for submission; write a new version directory instead")


def public_ok_hashes():
    """Folder hashes that scored as expected in public (never DIAG)."""
    ok = {}
    for r in read():
        if r["event"] == "scored" and r.get("ok") and r["phase"] == "public":
            ok.setdefault(r["system"], set()).add(r["folder_sha"])
    return ok


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("uploaded")
    u.add_argument("zip")
    s = sub.add_parser("scored")
    s.add_argument("zip")
    s.add_argument("--system", required=True)
    s.add_argument("--score", type=float, required=True)
    s.add_argument("--ok", action="store_true", help="scored as expected (primary tier clearly ran)")
    s.add_argument("--receipt", default=None, help="portal receipt number")
    sub.add_parser("status")
    args = ap.parse_args()

    if args.cmd == "uploaded":
        b = built(args.zip)
        append({"event": "uploaded", "zip": args.zip, "phase": b["phase"], "systems": sorted(b["folders"])})
    elif args.cmd == "scored":
        b = built(args.zip)
        append({"event": "scored", "zip": args.zip, "phase": b["phase"], "system": args.system,
                "folder_sha": b["folders"][args.system], "score": args.score, "ok": args.ok,
                **({"receipt": args.receipt} if args.receipt else {})})
    else:
        today = datetime.now(TORONTO).date().isoformat()
        print("slots used today:", slots_used(today) or "none")
        latest = {}
        for r in read():
            if r["event"] == "scored":
                latest[(r["phase"], r["system"])] = (r["score"], r["zip"])
        for (phase, system), (score, z) in sorted(latest.items()):
            print(f"  {phase:6s} {system:17s} {score:.4f}  {z}")


if __name__ == "__main__":
    main()
