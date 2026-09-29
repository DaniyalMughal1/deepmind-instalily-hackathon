"""Public proxy: on public_like rows changed by the variant, assume noiseless truth = the pinned reference value;
score gain at sigma = k * local sigma. Also per-hold-type breakdown of changed discharges rows."""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path("<repo>")
sys.path.insert(0, str(ROOT / "public_top5/tools"))
import localeval as le, pubsched
meta = json.loads((ROOT / "static/kit_meta.json").read_text())["hospital_queue"]
census = json.loads((ROOT / "static/census_summary.json").read_text())["hospital_queue"]["stats"]
obs = ["wait_time", "queue", "discharges"]; sig = {"wait_time": 26.66, "queue": 101.22, "discharges": 4.5077}
base, var, o, tv = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
mb, mv = le.load(base), le.load(var)
rng = np.random.default_rng(1234)
Yb, Yv, A = [], [], []
for e in range(40):
    kind = ["sustained", "order", "recovery", "composition"][e % 4]
    acts = pubsched.public_like(meta, 4000, rng, kind)
    init = {q: float(rng.uniform(census[q]["quantiles"]["min"], census[q]["quantiles"]["max"])) for q in obs}
    Yb.append([x[o] for x in mb.predict(dict(init), list(acts), {})]); Yv.append([x[o] for x in mv.predict(dict(init), list(acts), {})])
    A.append([[a[c] for c in meta["bounds"]] for a in acts])
Yb, Yv, A = np.array(Yb), np.array(Yv), np.array(A)
m = Yb != Yv
print(f"{o}: changed {m.mean():.4f}")
for k in (0.1, 0.25, 0.5, 1.0):
    s = k * sig[o]
    g = np.where(m, 1 / (1 + np.abs(Yv - tv) / s) - 1 / (1 + np.abs(Yb - tv) / s), 0).mean()
    print(f"  k={k}: obs gain {g:+.5f} -> system {g/3:+.5f}")
C = list(meta["bounds"]); r0 = np.array([meta["r"][c] for c in C])
import collections
cnt = collections.Counter(); dd = collections.defaultdict(list)
for e, t in zip(*np.where(m)):
    off = tuple(C[i][:3] for i in range(6) if abs(A[e, t, i] - r0[i]) > 1e-9)
    cnt[off] += 1; dd[off].append(Yb[e, t])
for kk, v in cnt.most_common(8):
    print("   ", kk, round(v / m.size, 4), "base med %.3f" % np.median(dd[kk]))
