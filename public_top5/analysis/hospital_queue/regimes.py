"""Regime exposure of the R1 dg<0.4 knob on category-mimic 4,000-step schedules (no truth; model-only)."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(HERE))
import localeval as le  # noqa: E402
import mimic  # noqa: E402

N_PER = int(sys.argv[1]) if len(sys.argv) > 1 else 50
st4 = le.load("models/release/st4/hospital_queue")
r1 = le.load("models/release/top5/R1/hospital_queue")
FL = 22.66386785888851
rows = {k: [] for k in ("kind", "dg", "st", "el", "ot", "up", "q4", "w4", "d4", "q1", "w1")}
for kind, init, acts in mimic.bank(N_PER):
    a = st4.predict(dict(init), list(acts), {})
    b = r1.predict(dict(init), list(acts), {})
    U = mimic.U_of(acts)
    rows["kind"] += [kind] * len(acts)
    rows["st"].append(U[:, 0]); rows["el"].append(U[:, 1]); rows["dg"].append(U[:, 2]); rows["up"].append(U[:, 3]); rows["ot"].append(U[:, 4])
    rows["q4"].append([x["queue"] for x in a]); rows["w4"].append([x["wait_time"] for x in a]); rows["d4"].append([x["discharges"] for x in a])
    rows["q1"].append([x["queue"] for x in b]); rows["w1"].append([x["wait_time"] for x in b])
K = np.array(rows.pop("kind"))
R = {k: np.concatenate([np.asarray(v, float) for v in vs]) for k, vs in rows.items()}
np.savez(HERE / "regimes_bank.npz", kind=K, **R)
out = {}
for kind in ("sustained", "order", "recovery", "composition", "all"):
    sel = np.ones(len(K), bool) if kind == "all" else K == kind
    low = sel & (R["dg"] < 0.4)
    q = R["q4"][low]
    o = {"share_dg_lt_0.4": round(low.sum() / sel.sum(), 4),
         "share_staff_lt_5": round((sel & (R["st"] < 5)).sum() / sel.sum(), 4),
         "share_up_lt_0.6": round((sel & (R["up"] < 0.6)).sum() / sel.sum(), 4)}
    if low.sum():
        o["st4_queue_bins_on_low_dg"] = {f"{a}-{b}": round(float(((q >= a) & (q < b)).mean()), 3)
                                         for a, b in ((0, 30), (30, 60), (60, 120), (120, 250), (250, 400))}
        o["r1_queue_below_floor_share_of_low"] = round(float((R["q1"][low] < FL - 1e-9).mean()), 3)
        o["r1_below_floor_mean_gap"] = round(float(np.mean(np.maximum(FL - R["q1"][low], 0))), 3)
        o["median_dg_on_low"] = round(float(np.median(R["dg"][low])), 3)
        o["share_low_dg_and_r_like"] = round(float(((R["st"][low] > 15) & (R["el"][low] < 3)).mean()), 3)
    out[kind] = o
sys.stdout.write(json.dumps(out, indent=1) + "\n")
