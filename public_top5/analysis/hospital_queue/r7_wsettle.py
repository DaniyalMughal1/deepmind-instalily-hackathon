"""R6/R7: settled-hold Little-law WAIT (analysis version of the hq_wsettle layer).
On a constant non-r hold with dg <= dgmax whose chain queue is saturated (Q >= qmin), after the hold has lasted
>= a0 steps, W is pulled toward the Little target T = k * (Q_chain - FL) / C(u) (C = capacity law of the dcap / dfloor
layers, current action; orientation lag tau_o), with blend weight wgt = clip((age - a0) / a1, 0, 1) * lam.
Settled local holds (interior s12.5 dg.57; APRBS s7.83 dg.4; late s7.83 dg.1, s15 dg.1/.25) give W D / (Q - FL) = 1.1-1.3;
at dg 0.75 (p) the ratio is ~0.56, so pulses are excluded (dg > dgmax untouched).
Reports local W score deltas (all / late t > 1150 / per run) and bite on test-like schedules (runner schedule)."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(ROOT / "build"))
import localeval as le  # noqa: E402
from _runner import schedule  # noqa: E402

FL = 22.66386785888851
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
P0 = {"k": 1.17, "a0": 30, "a1": 30, "lam": 1.0, "dgmax": 0.6, "qmin": 200.0, "tau_o": 10.0,
      "g_knots": [0.1, 0.25, 0.4, 0.75], "g": [0.4400750645922173, 0.5669356158425916, 0.5221349537654143, 0.31439706823633806],
      "b": [0.6416023066177945, 0.08102459976633014], "emin": 0.3, "wmax": 1000.0}
R5 = np.array([20.0, 0.0, 0.4, 0.6, 0.0])


def capacity(p, U):
    s, dg, ot = np.clip(U[:, 0], 1, 20), np.clip(U[:, 2], 0.1, 0.8), np.clip(U[:, 4], 0, 1)
    se = np.empty(len(s)); x = 20.0
    for i, v in enumerate(s):
        x = v if v < x else x + (v - x) / p["tau_o"]
        se[i] = x
    return se * np.interp(dg, p["g_knots"], p["g"]) * (1 + np.interp(dg, [0.4, 0.75], p["b"]) * ot)


def hold_age(U):
    age = np.zeros(len(U)); a = 0
    for i in range(len(U)):
        a = a + 1 if i > 0 and np.all(U[i] == U[i - 1]) else 0
        age[i] = a
    return age


def apply(p, U, q, w):
    cap = capacity(p, U)
    age = hold_age(U)
    isr = np.all(np.abs(U[:, :5] - R5) <= 1e-6, axis=1)
    T = np.minimum(p["k"] * np.maximum(q - FL, 0) / np.maximum(cap, p["emin"]), p["wmax"])
    wgt = np.clip((age - p["a0"]) / max(p["a1"], 1), 0, 1) * p["lam"]
    m = (~isr) & (np.clip(U[:, 2], 0.1, 0.8) <= p["dgmax"]) & (q >= p["qmin"])
    wgt = np.where(m, wgt, 0.0)
    return (1 - wgt) * w + wgt * T, wgt


def U_of(actions):
    return np.array([[float(a[c]) for c in C] for a in actions])


def local(p, base, verbose=True):
    runs = le.load_runs("hospital_queue")
    sig = le.sigmas(runs)
    tot = {}
    for r in runs:
        pr = le.predict(base, r)
        wn, wgt = apply(p, U_of(r["actions"]), pr["queue"], pr["wait_time"])
        y = r["y"]["wait_time"]
        sb = 1 / (1 + np.abs(pr["wait_time"] - y) / sig["wait_time"]); sn = 1 / (1 + np.abs(wn - y) / sig["wait_time"])
        for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150)):
            t0 = tot.setdefault(tag, [0.0, 0.0, 0])
            t0[0] += sb[m].sum(); t0[1] += sn[m].sum(); t0[2] += m.sum()
        if verbose and np.any(wgt > 0):
            idx = np.where(wgt > 0)[0]
            print(f"  {r['exp']:6s} changed {len(idx)} rows t{idx[0]+1}-{idx[-1]+1}  W base {sb.mean():.4f} new {sn.mean():.4f}")
    out = {}
    for tag, v in tot.items():
        out[tag] = (v[1] - v[0]) / v[2]
        print(f"  W {tag:4s} base {v[0]/v[2]:.4f} new {v[1]/v[2]:.4f} delta {(v[1]-v[0])/v[2]:+.5f} (system {(v[1]-v[0])/v[2]/3:+.5f}) n={v[2]}")
    return out


def bite(p, base, n_ep=20, seed=7):
    meta = json.loads((ROOT / "static" / "kit_meta.json").read_text())["hospital_queue"]
    mod = le.load(base)
    rng = np.random.default_rng(seed)
    ch, dd, tot = 0, [], 0
    for _ in range(n_ep):
        init = {"wait_time": float(rng.uniform(2, 5)), "queue": float(rng.uniform(30, 70)), "discharges": float(rng.uniform(8, 15))}
        acts = schedule(meta, 4000, rng)
        pr = mod.predict(dict(init), list(acts), {})
        q = np.array([x["queue"] for x in pr]); w = np.array([x["wait_time"] for x in pr])
        wn, wgt = apply(p, U_of(acts), q, w)
        ch += int((wgt > 0).sum()); tot += len(w); dd.append(wn - w)
    dd = np.concatenate(dd)
    print(f"  bite W changed {ch/tot:.3f} mean d {dd.mean():+.2f} mean|d| {np.abs(dd).mean():.2f} (on changed {np.abs(dd[dd != 0]).mean() if np.any(dd != 0) else 0:.2f}; up share {np.mean(dd[dd != 0] > 0) if np.any(dd != 0) else 0:.2f})")


if __name__ == "__main__":
    p = dict(P0)
    base = "models/release/top5/R5/hospital_queue"
    for a in sys.argv[1:]:
        k, v = a.split("=", 1)
        if k == "base":
            base = v
        else:
            p[k] = json.loads(v)
    print({k: v for k, v in p.items() if k not in ("g_knots", "g", "b")})
    local(p, base)
    bite(p, base)
