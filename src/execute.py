"""Execute approved P2/P3 specs exactly as saved (no regeneration). Per system, strictly in order:
E101 arms (A, B) -> E102 arms -> E103 long run (one sitting, long-run guard on).

  .venv/bin/python src/execute.py [--systems a,b] [--workers 4]

y0 policy (from the spec):
  contrast, fixed-state system : no re-roll (same-action arms should be replicates up to noise)
  contrast arm A               : re-roll toward the documented-range midpoint
  contrast arm B               : re-roll to match arm A's actual initial reading (tighter scale, more tries)
  long run                     : re-roll toward the opposite side of the range from the pilot's y0 (twin head)
Before every arm: re-check bounds/keys, budget, SLOW cumulative cap (1,800) via gw.run. Every executed arm's
run_id is written back into the spec; re-running skips completed arms (safe after a crash; use
`gw.py resume` for a run that died mid-way).
"""
import argparse
import json
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import Gateway, now  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from propose import SLOW_CAP, check_actions, doc_ranges  # noqa: E402
from schedules import FIXED_STATE  # noqa: E402

ORDER = ("E101", "E102", "E103")


def spec_path(system, exp_id):
    return ROOT / "systems" / system / "experiments" / f"{exp_id}.json"


def arm_target(system, spec, arm):
    y0 = spec["y0"]
    if spec["kind"] == "long_run":
        return {o: tuple(v) for o, v in y0["target"].items()}, 1.0, 200
    if system in FIXED_STATE or "target" not in y0:
        return None, 1.0, 1
    if arm == "A":
        return {o: tuple(v) for o, v in y0["target"].items()}, 1.0, 200
    ref = spec["runs"]["A"]["initial"]
    ranges = doc_ranges(system)
    return {o: (float(ref[o]), (hi - lo) / 12.0) for o, (lo, hi) in ranges.items()}, 1.0, 400


def run_system(system, meta):
    log = []
    with Gateway() as g:
        for exp_id in ORDER:
            path = spec_path(system, exp_id)
            spec = json.loads(path.read_text())
            if not spec.get("checks_passed"):
                raise SystemExit(f"{system} {exp_id}: automatic checks did not pass; refusing")
            spec.setdefault("runs", {})
            spec["status"] = "approved"
            for arm, body in spec["arms"].items():
                if arm in spec["runs"]:
                    continue
                bad = check_actions(meta, body["actions"])
                if bad:
                    raise SystemExit(f"{system} {exp_id}{arm}: {bad}")
                target, tol, tries = arm_target(system, spec, arm)
                run_id, initial, obs = g.run(system, body["actions"], exp_id=f"{exp_id}{arm}", purpose=spec["name"][:80],
                                             long=spec["kind"] == "long_run", reroll_target=target, reroll_tol=tol,
                                             max_cumulative=SLOW_CAP, reroll_max_tries=tries)
                spec["runs"][arm] = {"run_id": run_id, "initial": initial, "steps": len(obs), "ts": now()}
                path.write_text(json.dumps(spec, indent=1))
                log.append(f"{exp_id}{arm}:{len(obs)}")
            spec["status"] = "executed"
            path.write_text(json.dumps(spec, indent=1))
        remaining = g.budget(system)
    return system, log, remaining


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    meta = load()
    systems = args.systems.split(",") if args.systems else SYSTEMS
    sem = json.loads((ROOT / "data" / "api_semantics.json").read_text())
    workers = args.workers if sem.get("replacement_scope") == "per_system" else 1
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(run_system, s, meta[s]): s for s in systems}
        for f in as_completed(futs):
            s = futs[f]
            try:
                system, log, remaining = f.result()
                print(f"DONE {system}: {' '.join(log) or 'nothing new'} | remaining {remaining}", flush=True)
            except BaseException as exc:
                print(f"FAILED {s}: {exc!r}\n{traceback.format_exc(limit=3)}", flush=True)


if __name__ == "__main__":
    main()
