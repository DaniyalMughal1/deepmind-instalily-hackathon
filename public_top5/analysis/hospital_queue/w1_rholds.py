import json, sys
from pathlib import Path
import numpy as np
ROOT = Path("<repo>")
sys.path.insert(0, str(ROOT / "public_top5/tools"))
import localeval as le
F = sys.argv[1] if len(sys.argv) > 1 else "models/release/top5/R9/hospital_queue"
meta = json.loads((ROOT / "static/kit_meta.json").read_text())["hospital_queue"]
r0 = meta["r"]
runs = le.load_runs("hospital_queue")
C = list(meta["bounds"])
ages = [0, 1, 2, 3, 5, 8, 10, 13, 16, 20, 25, 30, 40, 60, 80, 120]
for r in runs:
    p = le.predict(F, r)
    isr = np.array([all(abs(a[c] - r0[c]) < 1e-9 for c in C) for a in r["actions"]])
    idx = np.where(isr)[0]
    if not len(idx): continue
    segs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
    for sg in segs:
        if len(sg) < 3: continue
        prev = r["actions"][sg[0] - 1] if sg[0] > 0 else None
        ps = "" if prev is None else " ".join(f"{c[:3]}{prev[c]:.3g}" for c in C if abs(prev[c] - r0[c]) > 1e-9)
        print(f"{r['exp']} R-hold t {sg[0]+1}-{sg[-1]+1} len {len(sg)} prev[{ps}]")
        for o in ("queue", "wait_time", "discharges"):
            tr = " ".join(f"{r['y'][o][sg[0]+a]:6.1f}" for a in ages if a < len(sg))
            mo = " ".join(f"{p[o][sg[0]+a]:6.1f}" for a in ages if a < len(sg))
            print(f"   {o[:4]} T {tr}\n   {o[:4]} M {mo}")
