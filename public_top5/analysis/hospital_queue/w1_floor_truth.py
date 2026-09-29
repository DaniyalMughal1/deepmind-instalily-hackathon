import json, sys
from pathlib import Path
import numpy as np
ROOT = Path("<repo>")
sys.path.insert(0, str(ROOT / "public_top5/tools"))
import localeval as le
meta = json.loads((ROOT / "static/kit_meta.json").read_text())["hospital_queue"]
r0 = meta["r"]; C = list(meta["bounds"])
F = "models/release/top5/R9/hospital_queue"
import collections
g = collections.defaultdict(list)
for r in le.load_runs("hospital_queue"):
    p = le.predict(F, r)
    y = r["y"]["queue"]
    for k in range(r["T"]):
        if np.isnan(y[k]) or y[k] > 24.5: continue
        a = r["actions"][k]
        off = tuple(f"{c[:3]}{a[c]:.3g}" for c in C if abs(a[c] - r0[c]) > 1e-9)
        g[off].append((y[k], p["queue"][k], r["y"]["wait_time"][k], p["wait_time"][k], r["y"]["discharges"][k], p["discharges"][k]))
for k, v in sorted(g.items(), key=lambda x: -len(x[1])):
    v = np.array(v)
    print(k, len(v), "Qtruth mean %.3f sd %.3f | Qmodel mean %.3f | W t %.3f m %.3f | D t %.3f (sd %.2f) m %.3f" % (v[:,0].mean(), v[:,0].std(), v[:,1].mean(), v[:,2].mean(), v[:,3].mean(), v[:,4].mean(), v[:,4].std(), v[:,5].mean()))
