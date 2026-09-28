"""R4 epidemic lane: evaluate built candidates vs the R3 base (local windows at sigma C=10, H=4; per-run t<=100;
test-like exposure; runtime). Usage: PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/epidemic/r4_eval.py"""
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(ROOT / "build"))
import localeval as le  # noqa: E402
from _runner import schedule  # noqa: E402

runs = le.load_runs("epidemic")
B = "models/release/top5/R3/epidemic"
C = {n: "models/release/top5/cand4/epidemic/" + n for n in ("r4_early_lag5", "r4_s0c0")}
S = {"daily_cases": 10.0, "hospital_load": 4.0}
W = [(0, 15), (15, 30), (30, 60), (60, 100), (100, 300), (300, 1150), (1150, 9999)]
PW = np.array([15, 15, 30, 40, 200, 850, 2850]) / 4000


def windows(f):
    acc = {o: {w: [] for w in W} for o in S}
    per = []
    for r in runs:
        p = le.predict(f, r)
        sc = {o: 1 / (1 + np.abs(p[o] - r["y"][o]) / S[o]) for o in S}
        for o in S:
            for w in W:
                m = (r["t"] > w[0]) & (r["t"] <= w[1])
                if m.any():
                    acc[o][w].append(sc[o][m])
        m = r["t"] <= 100
        per.append(float(np.mean([sc[o][m].mean() for o in S])))
    return {o: np.array([np.mean(np.concatenate(acc[o][w])) for w in W]) for o in S}, np.array(per)


meta = json.loads((ROOT / "static" / "kit_meta.json").read_text())["epidemic"]
census = json.loads((ROOT / "static" / "census_summary.json").read_text())["epidemic"]["stats"]
bw, bp = windows(B)
mb = le.load(B)
for n, f in C.items():
    cw, cp = windows(f)
    d = {o: cw[o] - bw[o] for o in S}
    sysd = float(np.mean([PW @ d[o] for o in S]))
    mc = le.load(f)
    rng = np.random.default_rng(7)
    frac = {o: [] for o in S}
    tt = []
    for ep in range(60):
        init = {k: float(rng.uniform(census[k]["quantiles"]["min"], census[k]["quantiles"]["max"])) for k in meta["observables"]}
        s = schedule(meta, 4000, rng)
        yb = mb.predict(dict(init), list(s), {})
        t0 = time.time()
        yc = mc.predict(dict(init), list(s), {})
        tt.append(time.time() - t0)
        for o in S:
            a = np.array([x[o] for x in yb]); c = np.array([x[o] for x in yc])
            frac[o].append(float(np.mean(np.abs(a - c) > 0.1 * S[o])))
    out = {"cand": n, "win_delta": {o: np.round(d[o], 4).tolist() for o in S}, "pub_weighted_sys_delta": round(sysd, 5),
           "per_run_t<=100": {"base": np.round(bp, 3).tolist(), "cand": np.round(cp, 3).tolist()},
           "testlike_frac_rows_moved_>0.1sigma": {o: round(float(np.mean(v)), 4) for o, v in frac.items()},
           "sec_per_episode_max": round(max(tt), 3)}
    sys.stdout.write(json.dumps(out) + "\n")
