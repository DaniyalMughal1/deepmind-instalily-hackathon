"""Local per-observable, per-segment response of the dg<0.4 scale knob y*(1-c*clip((x0-dg)/span,0,1)) on the only
dg<0.4 rows (E103L t1151-1420: W1 B1/B2 + W2 S1/S2). Base = st4 (knob-free); sigma = localeval pooled SD."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

runs = le.load_runs("hospital_queue")
sig = le.sigmas(runs)
r = [x for x in runs if x["exp"] == "E103L"][0]
p = le.predict("models/release/st4/hospital_queue", r)
dg = np.array([a["diagnostic_allocation"] for a in r["actions"]])
st = np.array([a["staffing"] for a in r["actions"]])
t = r["t"]
SEG = {"B1 dg.25 s7.8": (t >= 1151) & (t <= 1210), "B2 dg.10 s7.8": (t >= 1211) & (t <= 1300),
       "S1 dg.10 s15": (t >= 1301) & (t <= 1360), "S2 dg.25 s15": (t >= 1361) & (t <= 1420)}


def knob(y, c, x0=0.4, span=0.3):
    return y * (1 - c * np.clip((x0 - dg) / span, 0, 1))


def score(pred, o, m):
    return float(np.mean(1 / (1 + np.abs(pred[m] - r["y"][o][m]) / sig[o])))


CS = [0.0, 0.2, 0.3, 0.36, 0.45, 0.5, 0.55, 0.65, 0.75]
out = {"sigma": sig, "c_grid": CS}
low = dg < 0.4
for o in ("queue", "wait_time"):
    out[o] = {"all_low": [round(score(knob(p[o], c), o, low), 4) for c in CS]}
    for k, m in SEG.items():
        out[o][k] = [round(score(knob(p[o], c), o, m), 4) for c in CS]
    fine = np.linspace(0, 1, 101)
    v = [score(knob(p[o], c), o, low) for c in fine]
    out[o]["best_c_all_low"] = float(fine[int(np.argmax(v))])
    for k, m in SEG.items():
        v = [score(knob(p[o], c), o, m) for c in fine]
        out[o]["best_c_" + k] = float(fine[int(np.argmax(v))])
sys.stdout.write(json.dumps(out, indent=1) + "\n")
