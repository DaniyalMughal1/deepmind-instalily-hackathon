"""R5: Little-law WAIT guard + discharge capacity FLOOR on the R4 base (analysis versions of hq_wguard_r5 / hq_dfloor_r5).
Capacity C(u) = s_eff g(dg) (1 + b(dg) ot) (r4_capmean2_f0.json; s_eff instant down, tau_o up).
W guard:  E = EMA_tau(C) (E0 = C(r)); target T = c max(Q - FL, 0) / max(E, emin) on the CHAIN queue;
          W_L follows T with a = exp(-1/tw) relaxation but rises at most r_up per step; where Q >= qmin:
          W = clip(W_chain, (1 - dlo) W_L, (1 + dhi) W_L); elsewhere untouched.
D floor:  where Q_chain >= qsat and the action has been held >= age0 steps: D = max(D_chain, (1 - dfl) C).
Reports local score deltas (all / late t > 1150 / per run) and the bite on test-like 4,000-step runner schedules."""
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
CAP = json.loads((HERE / "r4_capmean2_f0.json").read_text())
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
P0 = {"c": 1.2, "tau": 30.0, "tw": 12.0, "r_up": 1.5, "emin": 0.3, "qmin": 120.0, "dlo": 0.35, "dhi": 0.35,
      "tau_o": 10.0, "wmax": 400.0, "qsat": 150.0, "age0": 0, "dfl": 0.15, "wg": 1, "df": 1}


def capacity(p, U):
    s, dg, ot = np.clip(U[:, 0], 1, 20), np.clip(U[:, 2], 0.1, 0.8), np.clip(U[:, 4], 0, 1)
    se = np.empty(len(s)); x = 20.0
    for i, v in enumerate(s):
        x = v if v < x else x + (v - x) / p["tau_o"]
        se[i] = x
    return se * np.interp(dg, CAP["g_knots"], CAP["g"]) * (1 + np.interp(dg, [0.4, 0.75], CAP["b"]) * ot)


def hold_age(U):
    age = np.zeros(len(U)); a = 0
    for i in range(len(U)):
        a = a + 1 if i > 0 and np.all(U[i] == U[i - 1]) else 0
        age[i] = a
    return age


def apply(p, U, q, w, d, w0):
    cap = capacity(p, U)
    n = len(q)
    e = 20.0 * float(np.interp(0.4, CAP["g_knots"], CAP["g"]))
    wl, x = np.empty(n), float(w0)
    a = np.exp(-1.0 / p["tw"])
    for t in range(n):
        e += (cap[t] - e) / p["tau"]
        tg = min(p["c"] * max(q[t] - FL, 0.0) / max(e, p["emin"]), p["wmax"])
        nx = a * x + (1 - a) * tg
        x = min(nx, x + p["r_up"]) if nx > x else nx
        wl[t] = x
    wn = w
    if p["wg"]:
        g = np.clip(w, (1 - p["dlo"]) * wl, (1 + p["dhi"]) * wl)
        wn = np.where(q >= p["qmin"], g, w)
    dn = d
    if p["df"]:
        age = hold_age(U)
        dn = np.where((q >= p["qsat"]) & (age >= p["age0"]), np.maximum(d, (1 - p["dfl"]) * cap), d)
    return wn, dn, wl, cap


def U_of(actions):
    return np.array([[float(a[c]) for c in C] for a in actions])


def local(p, base):
    runs = le.load_runs("hospital_queue")
    sig = le.sigmas(runs)
    tot = {}
    for r in runs:
        pr = le.predict(base, r)
        wn, dn, _, _ = apply(p, U_of(r["actions"]), pr["queue"], pr["wait_time"], pr["discharges"], r["initial"]["wait_time"])
        for o, new in (("wait_time", wn), ("discharges", dn)):
            y = r["y"][o]
            sb = 1 / (1 + np.abs(pr[o] - y) / sig[o]); sn = 1 / (1 + np.abs(new - y) / sig[o])
            for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150)):
                k = (o, tag)
                t0 = tot.setdefault(k, [0.0, 0.0, 0])
                t0[0] += sb[m].sum(); t0[1] += sn[m].sum(); t0[2] += m.sum()
            tot.setdefault((o, r["exp"]), [sb.mean(), sn.mean(), int((new != pr[o]).sum())])
    for k, v in tot.items():
        if k[1] in ("all", "late"):
            print(f"  {k[0]:10s} {k[1]:4s} base {v[0]/v[2]:.4f} new {v[1]/v[2]:.4f} delta {(v[1]-v[0])/v[2]:+.5f} (system {(v[1]-v[0])/v[2]/3:+.5f})")
        else:
            print(f"  {k[0]:10s} {k[1]:5s} base {v[0]:.4f} new {v[1]:.4f} changed {v[2]}")


def bite(p, base, n_ep=12, seed=7):
    meta = json.loads((ROOT / "static" / "kit_meta.json").read_text())["hospital_queue"]
    mod = le.load(base)
    rng = np.random.default_rng(seed)
    sig = {"wait_time": 26.66, "discharges": 4.5077}
    acc = {"wait_time": [], "discharges": []}
    for _ in range(n_ep):
        init = {"wait_time": float(rng.uniform(2, 5)), "queue": float(rng.uniform(30, 70)), "discharges": float(rng.uniform(8, 15))}
        acts = schedule(meta, 4000, rng)
        pr = mod.predict(dict(init), list(acts), {})
        q = np.array([x["queue"] for x in pr]); w = np.array([x["wait_time"] for x in pr]); d = np.array([x["discharges"] for x in pr])
        wn, dn, _, _ = apply(p, U_of(acts), q, w, d, init["wait_time"])
        acc["wait_time"].append(np.abs(wn - w) / sig["wait_time"]); acc["discharges"].append(np.abs(dn - d) / sig["discharges"])
    for o, v in acc.items():
        v = np.concatenate(v)
        print(f"  bite {o:10s} changed {np.mean(v > 1e-9):.3f} mean|d|/sig {v.mean():.4f} (on changed {v[v > 1e-9].mean() if np.any(v > 1e-9) else 0:.3f})")


if __name__ == "__main__":
    p = dict(P0)
    base = "models/release/top5/R4/hospital_queue"
    for a in sys.argv[1:]:
        k, v = a.split("=", 1)
        if k == "base":
            base = v
        else:
            p[k] = json.loads(v)
    print(p)
    local(p, base)
    bite(p, base)
