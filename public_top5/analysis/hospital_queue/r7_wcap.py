"""R7/R8: settled-hold UPPER Little guard on WAIT (analysis version of the hq_wcap_r7 layer).
Settled local holds with dg <= 0.57 give W * D / (Q - FL) = 1.07-1.23 (E103L t121-420, t986-1150, late t1211-1420),
but the fitted chain's wait on long saturated holds at higher staffing sits at k = 1.6-2.6 (late t1321-1420: chain 33-37
vs truth 19-31; public-like JU holds s14-18 give chain k 2.0-2.6). On a constant hold (age >= a0) whose chain queue is
stationary (|Q_t - Q_{t-L}| <= dq) and >= qmin with dg <= dgmax:  W <= kmax * (Q - FL) / E,  E = EMA_tau(D_out),
applied with ramp weight clip((age - a0) / a1, 0, 1).  kmin > 0 adds the mirror LOWER bound W >= kmin * (Q - FL) / E
on the same settled rows (the R8 follow-up).  Draining / filling transients (k 1.7-2.4 after pulses) and pulse
rows (dg > dgmax, ratio ~0.56) are untouched; the guard never raises W.
CLI: .venv/bin/python public_top5/analysis/hospital_queue/r7_wcap.py [base=...] [k=v ...]"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(ROOT / "build"))
import localeval as le  # noqa: E402
import pubsched as ps  # noqa: E402
from _runner import schedule  # noqa: E402

FL = 22.66386785888851
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
P0 = {"kmin": 0.0, "kmax": 1.4, "a0": 40, "a1": 20, "L": 20, "dq": 12.0, "qmin": 120.0, "dgmax": 0.6, "tau": 10.0, "emin": 0.3}


def hold_age(U):
    age = np.zeros(len(U)); a = 0
    for i in range(len(U)):
        a = a + 1 if i > 0 and np.all(U[i] == U[i - 1]) else 0
        age[i] = a
    return age


def apply(p, U, q, w, d):
    n = len(q)
    e = np.empty(n); x = float(d[0])
    for t in range(n):
        x += (float(d[t]) - x) / max(p["tau"], 1.0)
        e[t] = x
    age = hold_age(U)
    L = int(p["L"])
    qlag = np.concatenate([np.full(L, np.nan), q[:-L]]) if n > L else np.full(n, np.nan)
    stat = np.abs(q - qlag) <= p["dq"]
    Lt = np.maximum(q - FL, 0.0) / np.maximum(e, p["emin"])
    B = p["kmax"] * Lt
    Bl = p["kmin"] * Lt
    wgt = np.clip((age - p["a0"]) / max(p["a1"], 1), 0, 1)
    m = stat & (q >= p["qmin"]) & (np.clip(U[:, 2], 0.1, 0.8) <= p["dgmax"] + 1e-12)
    wgt = np.where(m, wgt, 0.0)
    return w - wgt * np.maximum(w - B, 0.0) + wgt * np.maximum(Bl - w, 0.0), wgt


def U_of(actions):
    return np.array([[float(a[c]) for c in C] for a in actions])


def local(p, base, verbose=True):
    runs = le.load_runs("hospital_queue")
    sig = le.sigmas(runs)
    tot = {}
    for r in runs:
        pr = le.predict(base, r)
        wn, wgt = apply(p, U_of(r["actions"]), pr["queue"], pr["wait_time"], pr["discharges"])
        y = r["y"]["wait_time"]
        sb = 1 / (1 + np.abs(pr["wait_time"] - y) / sig["wait_time"]); sn = 1 / (1 + np.abs(wn - y) / sig["wait_time"])
        for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150)):
            t0 = tot.setdefault(tag, [0.0, 0.0, 0])
            t0[0] += sb[m].sum(); t0[1] += sn[m].sum(); t0[2] += m.sum()
        ch = np.where(np.abs(wn - pr["wait_time"]) > 1e-9)[0]
        if verbose and len(ch):
            segs = np.split(ch, np.where(np.diff(ch) > 1)[0] + 1)
            desc = " ".join(f"t{s[0]+1}-{s[-1]+1}:{(sn[s]-sb[s]).sum():+.2f}" for s in segs)
            print(f"  {r['exp']:6s} changed {len(ch)} rows  {desc}")
    out = {}
    for tag, v in tot.items():
        out[tag] = (v[1] - v[0]) / v[2]
        if verbose:
            print(f"  W {tag:4s} base {v[0]/v[2]:.4f} new {v[1]/v[2]:.4f} delta {(v[1]-v[0])/v[2]:+.5f} (system {(v[1]-v[0])/v[2]/3:+.5f}) n={v[2]}")
    return out


def bite(p, base, fam="public_like", n_ep=20, seed=7, sig_w=26.6601):
    meta = json.loads((ROOT / "static" / "kit_meta.json").read_text())["hospital_queue"]
    mod = le.load(base)
    rng = np.random.default_rng(seed)
    gen = schedule if fam == "runner" else ps.FAMILIES[fam]
    ch, dd, tot = 0, [], 0
    for _ in range(n_ep):
        init = {"wait_time": float(rng.uniform(2, 5)), "queue": float(rng.uniform(30, 70)), "discharges": float(rng.uniform(8, 15))}
        acts = gen(meta, 4000, rng)
        pr = mod.predict(dict(init), list(acts), {})
        q = np.array([x["queue"] for x in pr]); w = np.array([x["wait_time"] for x in pr]); d = np.array([x["discharges"] for x in pr])
        wn, wgt = apply(p, U_of(acts), q, w, d)
        ch += int((np.abs(wn - w) > 1e-9).sum()); tot += len(w); dd.append(wn - w)
    dd = np.concatenate(dd)
    b = np.minimum(np.abs(dd) / sig_w, 1).mean() / 3
    print(f"  bite[{fam}] W changed {ch/tot:.3f} mean d {dd.mean():+.2f} mean|d| {np.abs(dd).mean():.2f} system-bite {b:.4f}")
    return b


if __name__ == "__main__":
    p = dict(P0)
    base = "models/release/top5/R6/hospital_queue"
    for a in sys.argv[1:]:
        k, v = a.split("=", 1)
        if k == "base":
            base = v
        else:
            p[k] = json.loads(v)
    print(p)
    local(p, base)
    for fam in ("public_like", "runner"):
        bite(p, base, fam)
