import json, sys, time
from pathlib import Path
import numpy as np
ROOT = Path("<repo>")
sys.path.insert(0, str(ROOT / "public_top5/tools"))
import localeval as le, pubsched
base = sys.argv[1]; var = sys.argv[2]
runs = le.load_runs("hospital_queue"); sig = le.sigmas(runs)
obs = ["wait_time", "queue", "discharges"]
for k in (1.0, 0.25):
    tot = {o: [0.0, 0] for o in obs}; per = {}
    for r in runs:
        pb = le.predict(base, r); pv = le.predict(var, r)
        dr = 0; nr = 0
        for o in obs:
            y = r["y"][o]; ok = ~np.isnan(y)
            sb = 1 / (1 + np.abs(pb[o][ok] - y[ok]) / (k * sig[o])); sv = 1 / (1 + np.abs(pv[o][ok] - y[ok]) / (k * sig[o]))
            tot[o][0] += (sv - sb).sum(); tot[o][1] += ok.sum(); dr += (sv - sb).sum() / 3; nr += ok.sum() / 3
        per[r["exp"]] = round(dr / nr, 5)
    allv = np.mean([tot[o][0] / tot[o][1] for o in obs])
    print(f"sigma x{k}: all {allv:+.5f} per-obs " + " ".join(f"{o[:4]} {tot[o][0]/tot[o][1]:+.5f}" for o in obs), "per-run", per)
# public exposure
meta = json.loads((ROOT / "static/kit_meta.json").read_text())["hospital_queue"]
census = json.loads((ROOT / "static/census_summary.json").read_text())["hospital_queue"]["stats"]
mb, mv = le.load(base), le.load(var)
rng = np.random.default_rng(1234)
ch = {o: [] for o in obs}; ad = {o: [] for o in obs}; tt = []
for e in range(40):
    kind = ["sustained", "order", "recovery", "composition"][e % 4]
    acts = pubsched.public_like(meta, 4000, rng, kind)
    init = {q: float(rng.uniform(census[q]["quantiles"]["min"], census[q]["quantiles"]["max"])) for q in obs}
    rb = mb.predict(dict(init), list(acts), {})
    t0 = time.time(); rv = mv.predict(dict(init), list(acts), {}); tt.append(time.time() - t0)
    for o in obs:
        yb = np.array([x[o] for x in rb]); yv = np.array([x[o] for x in rv])
        ch[o].append(np.mean(yb != yv)); ad[o].append(np.mean(np.abs(yb - yv)))
print("public_like 40x4000: " + " | ".join(f"{o}: changed {np.mean(ch[o]):.4f} mean|d| {np.mean(ad[o]):.4f} (changed rows {np.mean(ad[o])/max(np.mean(ch[o]),1e-12):.3f})" for o in obs), f"| runtime max {max(tt):.3f}s")
