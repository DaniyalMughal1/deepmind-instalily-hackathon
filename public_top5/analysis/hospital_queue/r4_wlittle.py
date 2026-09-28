"""R4: Little-law wait GUARD (analysis version of hq_wlittle_r4). Mean capacity law C(u) = s g(dg) (1 + b(dg) ot)
(r4_capmean.json; staffing increases lag with tau_o, decreases instant), lagged throughput E = EMA_tau(C) from C(r),
W_L recursion W_L = a W_L + (1 - a) c max(Q - FL, 0) / max(E, emin) on the CHAIN queue. Where the chain queue >= qmin,
wait = clip(W_chain, (1 - dlo) W_L, (1 + dhi) W_L); elsewhere untouched. Reports local W score (all / late / per run)
and the bite on the test-like bank."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(HERE))
import localeval as le  # noqa: E402

FL = 22.66386785888851
CAP = json.loads((HERE / "r4_capmean.json").read_text())
P0 = {"FL": FL, "c": 1.2, "tau": 30.0, "a": 0.92, "emin": 0.5, "qmin": 120.0, "dlo": 0.35, "dhi": 0.35, "tau_o": 10.0,
      "g_knots": CAP["g_knots"], "g": CAP["g"], "b": CAP["b"]}
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]


def capacity(p, U):
    s, dg, ot = U[:, 0], U[:, 2], U[:, 4]
    se = np.empty(len(s)); x = 20.0
    for i, v in enumerate(s):
        x = v if v < x else x + (v - x) / p["tau_o"]
        se[i] = x
    return se * np.interp(dg, p["g_knots"], p["g"]) * (1 + np.interp(dg, [0.4, 0.75], p["b"]) * ot)


def wl_path(p, U, q, w0):
    cap = capacity(p, U)
    e = float(np.interp(0.4, p["g_knots"], p["g"])) * 20.0
    w = float(w0)
    out = np.empty(len(q))
    for t in range(len(q)):
        e += (cap[t] - e) / p["tau"]
        w = p["a"] * w + (1 - p["a"]) * p["c"] * max(q[t] - p["FL"], 0.0) / max(e, p["emin"])
        out[t] = w
    return out


def apply(p, U, q, w, w0):
    wl = wl_path(p, U, q, w0)
    g = np.clip(w, (1 - p["dlo"]) * wl, (1 + p["dhi"]) * wl)
    return np.where(q >= p["qmin"], g, w), wl


def U_of(actions):
    return np.array([[float(a[c]) for c in C] for a in actions])


if __name__ == "__main__":
    p = dict(P0)
    for a in sys.argv[1:]:
        k, v = a.split("=", 1)
        p[k] = json.loads(v)
    runs = le.load_runs("hospital_queue")
    sig = le.sigmas(runs)["wait_time"]
    base = "models/release/top5/R3/hospital_queue"
    tot = {"all": [0, 0, 0], "late": [0, 0, 0], "le1150": [0, 0, 0]}
    for r in runs:
        pr = le.predict(base, r)
        wn, wl = apply(p, U_of(r["actions"]), pr["queue"], pr["wait_time"], r["initial"]["wait_time"])
        Wt = r["y"]["wait_time"]
        sb = 1 / (1 + np.abs(pr["wait_time"] - Wt) / sig); sn = 1 / (1 + np.abs(wn - Wt) / sig)
        print(f"{r['exp']:5s} changed {int((wn != pr['wait_time']).sum()):4d}  W score base {sb.mean():.4f} new {sn.mean():.4f} ({sn.mean() - sb.mean():+.4f})")
        for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150), ("le1150", r["t"] <= 1150)):
            tot[tag][0] += sb[m].sum(); tot[tag][1] += sn[m].sum(); tot[tag][2] += m.sum()
    for tag, (a_, b_, n) in tot.items():
        print(f"[{tag}] W base {a_ / n:.4f} new {b_ / n:.4f} delta {(b_ - a_) / n:+.5f} (system {(b_ - a_) / n / 3:+.5f})")
