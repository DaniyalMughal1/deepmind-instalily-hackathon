"""Local late-row scores (E103L t1151-1420) of the dglevel law vs the R1 knob, per segment and observable."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(HERE))
import dglevel  # noqa: E402
import localeval as le  # noqa: E402

runs = le.load_runs("hospital_queue")
sig = le.sigmas(runs)
r = [x for x in runs if x["exp"] == "E103L"][0]
p = le.predict("models/release/st4/hospital_queue", r)
p1 = le.predict("models/release/top5/R1/hospital_queue", r)
dg = np.array([a["diagnostic_allocation"] for a in r["actions"]])
t = r["t"]
SEG = {"B1": (t >= 1151) & (t <= 1210), "B2": (t >= 1211) & (t <= 1300), "S1": (t >= 1301) & (t <= 1360),
       "S2": (t >= 1361) & (t <= 1420)}
low = dg < 0.4


def sc(pred, o, m):
    return float(np.mean(1 / (1 + np.abs(pred[m] - r["y"][o][m]) / sig[o])))


def report(q, w):
    d = {"queue": round(sc(q, "queue", low), 4), "wait": round(sc(w, "wait_time", low), 4)}
    for k, m in SEG.items():
        d[k] = (round(sc(q, "queue", m), 3), round(sc(w, "wait_time", m), 3))
    return d


res = {"R1_knob_c0.45": report(p1["queue"], p1["wait_time"])}
kw = dict(json.loads(sys.argv[1])) if len(sys.argv) > 1 else {}
best = None
for tdn in (5, 10, 15, 20, 25, 30, 40):
    for tup in (24, 48, 72):
        for L2 in (190.0, 207.25, 220.0):
            q, w = dglevel.apply(p["queue"], p["wait_time"], dg, L2=L2, tau_dn=tdn, tau_up=tup, **kw)
            s = sc(q, "queue", low) + sc(w, "wait_time", low)
            if best is None or s > best[0]:
                best = (s, tdn, tup, L2)
res["best_grid"] = {"tau_dn": best[1], "tau_up": best[2], "L2": best[3]}
q, w = dglevel.apply(p["queue"], p["wait_time"], dg, L2=best[3], tau_dn=best[1], tau_up=best[2], **kw)
res["dglevel_best"] = report(q, w)
q, w = dglevel.apply(p["queue"], p["wait_time"], dg, **kw)
res["dglevel_default(207.25,20,48)"] = report(q, w)
q, w = dglevel.apply(p["queue"], p["wait_time"], dg, tau_dn=1.0, tau_up=1.0, **kw)
res["dglevel_instant"] = report(q, w)
sys.stdout.write(json.dumps(res, indent=1) + "\n")
