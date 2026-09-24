"""Validate a submission ZIP exactly as built, under the scoring runtime.

  python build/harness.py subs/zips/PUBLIC_0923_1330_ab12cd34.zip [--episodes 40] [--docker] [--expect-primary]

Each system folder runs in a fresh Python 3.12 process with numpy 2.3.5,
scipy 1.16.3, scikit-learn 1.7.2, joblib 1.5.2 (via uv, or Docker with 2 CPUs /
3 GiB / no network when --docker is given), cwd = a scratch dir, importing
predict.py by file path. PASS requires: no failures on 40 synthetic 4,000-step
episodes + 10 census-initial episodes + adversarial cases, determinism, and projected time <= 150 s.
--expect-primary: every synthetic / census episode must come from the model's primary tier (no silent fallback).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = ["numpy==2.3.5", "scipy==1.16.3", "scikit-learn==1.7.2", "joblib==1.5.2"]
LOCAL_BUDGET_S = 150.0


DOCKER_IMAGE = "gt-harness:py312-pinned"


def ensure_docker_image():
    """Bake the pinned scoring deps into an image once (needs network), so runs can use --network none."""
    if subprocess.run(["docker", "image", "inspect", DOCKER_IMAGE], capture_output=True).returncode == 0:
        return
    dockerfile = f"FROM python:3.12-slim\nRUN pip install --no-cache-dir {' '.join(PINS)}\n"
    subprocess.run(["docker", "build", "-t", DOCKER_IMAGE, "-"], input=dockerfile, text=True, check=True)


def run_folder(folder, system, meta_path, episodes, seed, docker, expect_primary=False):
    runner = ROOT / "build" / "_runner.py"
    static_dir = ROOT / "static"
    if docker:
        cmd = ["docker", "run", "--rm", "--network", "none", "--cpus", "2", "--memory", "3g",
               "-v", f"{folder.parent}:/sub:ro", "-v", f"{runner}:/h/_runner.py:ro", "-v", f"{meta_path}:/h/meta.json:ro",
               "-v", f"{static_dir}:/h/static:ro", "-w", "/tmp", DOCKER_IMAGE,
               "python", "/h/_runner.py", f"/sub/{system}", system, "/h/meta.json", str(episodes), str(seed), "/h/static"]
        if expect_primary:
            cmd.append("--expect-primary")
    else:
        cmd = ["uv", "run", "--no-project", "--python", "3.12"]
        for pin in PINS:
            cmd += ["--with", pin]
        cmd += ["python", str(runner), str(folder), system, str(meta_path), str(episodes), str(seed), str(static_dir)]
        if expect_primary:
            cmd.append("--expect-primary")
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=tempfile.gettempdir(), timeout=1500)
    lines = [l for l in proc.stdout.splitlines() if l.startswith("{")]
    if proc.returncode != 0 or not lines:
        return {"system": system, "failures": [{"case": "process", "error": (proc.stderr or proc.stdout)[-1500:]}]}
    return json.loads(lines[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--docker", action="store_true")
    ap.add_argument("--expect-primary", action="store_true", help="fail if any episode is served by a fallback tier")
    args = ap.parse_args()

    meta_path = ROOT / "static" / "kit_meta.json"
    if args.docker:
        ensure_docker_image()
    tmp = Path(tempfile.mkdtemp(prefix="gt_harness_"))
    try:
        with zipfile.ZipFile(args.zip) as zf:
            names = zf.namelist()
            bad = [n for n in names if n.startswith("/") or ".." in n.split("/") or "__MACOSX" in n or n.endswith(".DS_Store")]
            if bad:
                raise SystemExit(f"FAIL: unsafe or junk entries: {bad[:5]}")
            zf.extractall(tmp)
        systems = sorted({n.split("/")[0] for n in names})
        all_ok = True
        for system in systems:
            if not (tmp / system / "predict.py").is_file():
                print(f"FAIL {system}: no predict.py at folder top")
                all_ok = False
                continue
            res = run_folder(tmp / system, system, meta_path, args.episodes, args.seed, args.docker, args.expect_primary)
            slow = res.get("projected_40_s", 0) > LOCAL_BUDGET_S
            ok = not res["failures"] and not slow
            all_ok &= ok
            status = "PASS" if ok else "FAIL"
            print(f"{status} {system:17s} projected_40={res.get('projected_40_s')}s load={res.get('load_s')}s"
                  f" max_episode={res.get('max_episode_s')}s peak_mem={res.get('peak_mb')}MB cases={res.get('cases')}"
                  f" tiers={res.get('tiers')} failures={len(res['failures'])}")
            if res.get("adversarial_tiers"):
                print(f"     adversarial tiers: {res['adversarial_tiers']}")
            for f in res["failures"][:5]:
                print(f"     - {f['case']}: {f['error'][:300]}")
        print("HARNESS", "PASS" if all_ok else "FAIL")
        sys.exit(0 if all_ok else 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
