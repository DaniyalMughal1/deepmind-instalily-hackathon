"""Stage byte copies of the public-max folders (public_top5/state.json) for a restore ZIP, verifying every folder sha.

  .venv/bin/python public_top5/tools/stage_best.py --out models/release/top5/BEST_<tag> [--systems a,b | --all]

Default systems: those whose latest public upload scored below the public-max folder (the restore set). Then build with
  .venv/bin/python build/make.py --phase public --source <out> --systems <same list> --note "PUBLIC_TOP5 RESTORE ..."
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mkvariant import ROOT, folder_sha  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--systems")
    g.add_argument("--all", action="store_true")
    a = ap.parse_args()
    state = json.loads((ROOT / "public_top5" / "state.json").read_text())
    best, latest = state["systems"], state.get("latest", {})
    if a.all:
        systems = sorted(best)
    elif a.systems:
        systems = a.systems.split(",")
    else:
        systems = sorted(s for s in best if latest.get(s, {}).get("folder_sha") != best[s]["folder_sha"]
                         and latest[s]["score"] < best[s]["score"])
    out = ROOT / a.out
    if out.exists():
        sys.exit(f"refusing: {out} exists")
    for s in systems:
        src = ROOT / best[s]["source"]
        if folder_sha(src) != best[s]["folder_sha"]:
            sys.exit(f"{s}: source {src} sha differs from state.json")
        shutil.copytree(src, out / s, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".*"))
        if folder_sha(out / s) != best[s]["folder_sha"]:
            sys.exit(f"{s}: staged copy sha differs")
    sys.stdout.write(json.dumps({"out": a.out, "systems": systems,
                                 "scores": {s: best[s]["score"] for s in systems}}) + "\n")


if __name__ == "__main__":
    main()
