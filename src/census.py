"""Free reset census: initial-observation distributions per system.

  .venv/bin/python src/census.py run --n 60 [--systems a,b]   # resets are free; <=5/s
  .venv/bin/python src/census.py analyze                       # -> static/census_summary.json

Every reset anywhere (re-rolls, API test, runs) is appended to data/census/<sys>.jsonl
by gw.py, so the census keeps growing for free.

'fixed' is decided later against the measurement noise sigma_n estimated from pilot
hold tails: an observable is fixed-at-reset if census sd <= ~1.2 sigma_n.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import DATA, Gateway, read_jsonl  # noqa: E402
from kitmeta import ROOT, SYSTEMS  # noqa: E402

STATIC = Path(os.environ.get("GT_STATIC_DIR", ROOT / "static"))


def run(systems, n, rate=5.0):
    with Gateway() as g:
        for s in systems:
            if g.open_long_run(s):
                print(f"skip {s}: long run open")
                continue
            with g.lock(s):
                for i in range(n):
                    t0 = time.monotonic()
                    try:
                        g.reset(s, "census")
                    except Exception as exc:  # throttling etc.: back off once, then move on
                        print(f"{s}: reset {i} failed ({exc}); backing off 10 s")
                        time.sleep(10)
                        continue
                    time.sleep(max(0.0, 1.0 / rate - (time.monotonic() - t0)))
            print(f"{s}: {len(read_jsonl(DATA / 'census' / f'{s}.jsonl'))} census samples")


def analyze():
    summary = {}
    for s in SYSTEMS:
        rows = read_jsonl(DATA / "census" / f"{s}.jsonl")
        if not rows:
            continue
        ids = [r["run_id"] for r in rows]
        if len(set(ids)) != len(ids):
            print(f"WARNING {s}: duplicate run_ids in census (cached resets?)")
        obs = list(rows[0]["observation"])
        x = np.array([[float(r["observation"][o]) for o in obs] for r in rows])
        stats = {}
        for j, o in enumerate(obs):
            col = x[:, j]
            q = np.quantile(col, [0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0])
            stats[o] = {"n": int(len(col)), "mean": float(col.mean()), "sd": float(col.std(ddof=1)) if len(col) > 1 else 0.0,
                        "robust_sd": float((q[4] - q[2]) / 1.349), "quantiles": dict(zip(
                            ["min", "q10", "q25", "median", "q75", "q90", "max"], map(float, q)))}
        corr = np.corrcoef(x.T).round(3).tolist() if len(rows) > 2 else None
        summary[s] = {"observables": obs, "n": len(rows), "stats": stats, "corr": corr}
        print(f"\n{s} (n={len(rows)})")
        for o in obs:
            st = stats[o]
            print(f"  {o:20s} mean={st['mean']:12.5g} sd={st['sd']:10.4g} "
                  f"q10={st['quantiles']['q10']:10.4g} q90={st['quantiles']['q90']:10.4g}")
        if corr:
            strong = [(obs[i], obs[j], corr[i][j]) for i in range(len(obs)) for j in range(i + 1, len(obs)) if abs(corr[i][j]) > 0.8]
            for a, b, c in strong:
                print(f"  strong t=0 relation: {a} ~ {b} (r={c})")
    out = STATIC / "census_summary.json"
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "analyze"])
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--systems")
    args = ap.parse_args()
    if args.cmd == "run":
        run(args.systems.split(",") if args.systems else SYSTEMS, args.n)
    else:
        analyze()
