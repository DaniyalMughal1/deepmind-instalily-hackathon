"""R4: local per-observable / per-run / late-row deltas of the cand4 candidates vs the R3 base (sigma = local SD).
System delta = mean over the three observables. Also times one 4,000-step test-like episode per candidate."""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(ROOT / "build"))
sys.path.insert(0, str(HERE))
import localeval as le  # noqa: E402
import mimic  # noqa: E402
from _runner import schedule  # noqa: E402

BASE = "models/release/top5/R3/hospital_queue"
CANDS = sys.argv[1:] or ["r4_s5ext", "r4_fillenv", "r4_dcap"]
runs = le.load_runs("hospital_queue")
sig = le.sigmas(runs)
PB = {r["run_id"]: le.predict(BASE, r) for r in runs}
for c in CANDS:
    f = f"models/release/top5/cand4/hospital_queue/{c}"
    agg = {tag: {o: [0.0, 0.0, 0] for o in sig} for tag in ("all", "late")}
    per_run = {}
    for r in runs:
        pc = le.predict(f, r)
        dsum = 0.0
        for o in sig:
            sb = 1 / (1 + np.abs(PB[r["run_id"]][o] - r["y"][o]) / sig[o])
            sc = 1 / (1 + np.abs(pc[o] - r["y"][o]) / sig[o])
            dsum += (sc.mean() - sb.mean()) / 3
            for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150)):
                agg[tag][o][0] += sb[m].sum(); agg[tag][o][1] += sc[m].sum(); agg[tag][o][2] += m.sum()
        per_run[r["exp"]] = round(dsum, 5)
    out = {}
    for tag in agg:
        d = {o: (v[1] - v[0]) / v[2] for o, v in agg[tag].items() if v[2]}
        out[tag] = {"system": round(sum(d.values()) / 3, 5), **{o: round(x, 5) for o, x in d.items()}}
    mod = le.load(f)
    rng = np.random.default_rng(1)
    acts = schedule(mimic.META, 4000, rng)
    t0 = time.perf_counter()
    mod.predict({"wait_time": 3.5, "queue": 50.0, "discharges": 11.8}, acts, {})
    dt = time.perf_counter() - t0
    print(c, "local", out, "per_run", per_run, f"sec/episode {dt:.3f}")
