"""Run the Day-1 fixed-length pilots (r -> p -> r) through gw.py.

  .venv/bin/python src/run_pilots.py --systems market            # first one, watch it live
  .venv/bin/python src/run_pilots.py                              # the rest (parallel only if safe)

Refuses to run in parallel unless data/api_semantics.json says replacement is per system.
Wednesday cumulative cap per system: 350 credits (plan §5).
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import DATA, Gateway, read_jsonl  # noqa: E402
from kitmeta import SYSTEMS, load  # noqa: E402
from schedules import pilot, reroll_target  # noqa: E402
from census import STATIC  # noqa: E402

WED_CAP = 350


def already_piloted(system):
    for wal in (DATA / "runs" / system).glob("*.jsonl"):
        head = next((r for r in read_jsonl(wal) if r["kind"] == "header"), None)
        if head and head.get("exp_id") == "P1":
            return True
    return False


def one(system, census):
    meta = load()[system]
    actions = pilot(system, meta=meta)
    target = reroll_target(system, census)
    with Gateway() as g:
        run_id, initial, obs = g.run(system, actions, exp_id="P1", purpose=f"pilot {meta['prior_class']}",
                                     reroll_target=target, reroll_tol=0.8, max_cumulative=WED_CAP)
    return system, run_id, len(obs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    systems = args.systems.split(",") if args.systems else SYSTEMS
    systems = [s for s in systems if not already_piloted(s)]
    census_path = STATIC / "census_summary.json"
    census = json.loads(census_path.read_text()) if census_path.exists() else {}
    sem_path = DATA / "api_semantics.json"
    parallel = False
    if sem_path.exists():
        parallel = json.loads(sem_path.read_text()).get("replacement_scope") == "per_system"
    if len(systems) > 1 and not parallel:
        print("api_semantics.json missing or replacement is global -> running pilots sequentially")
    workers = args.workers if parallel else 1
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, s, census) for s in systems]
        for f in as_completed(futures):
            system, run_id, n = f.result()
            print(f"DONE {system}: run {run_id} ({n} steps)")


if __name__ == "__main__":
    main()
