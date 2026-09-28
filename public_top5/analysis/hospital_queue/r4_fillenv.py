"""R4: mass-balance FILL lower envelope for the queue (analysis version of the hq_fillenv_r4 layer).
  q(t) = min(max(q(t-1) + N_lo(q, el) - kappa * C(u), FL), top(dg)),  q(0) = FL
  N_lo = A0 - loss_hi(q) + el * phi_lo(q)      (routine arrivals minus a high door-loss curve + electives admitted only
                                                 while the queue is short; local stock-flow identity, q75 losses)
  C    = s * g(dg) * (1 + b(dg) ot)  (mean capacity law r4_capmean.json), kappa >= 1 keeps it an upper bound
  top  = min(PIN, L(dg)) with L the dglevel points; PIN = mbenv pin_lo
Output queue = max(chain queue, q). Checks: violations vs local truth (q > truth + tol), local score delta (all / late),
and bite on the test-like bank."""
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
P0 = {"A0": 11.48, "kappa": 1.2, "PIN": 298.33916287191227, "dg_min": 0.4,
      "loss_q": [0, 60, 90, 120, 150, 180, 210, 240, 270, 305, 315, 325, 340],
      "loss_v": [0.15, 0.4, 0.5, 0.7, 1.5, 2.1, 2.4, 3.3, 3.9, 5.1, 5.1, 8.6, 12.7],
      "phi_q": [0, 150, 165, 195, 210], "phi_v": [1.0, 1.0, 0.85, 0.15, 0.0],
      "L_dg": [0.1, 0.25, 0.4], "L_v": [158.6, 207.25, 309.8589],
      "g_knots": [0.1, 0.25, 0.4, 0.75], "g": [0.5, 0.65, 0.62, 0.36], "b": [1.15, 0.6]}
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]


def envelope(p, U):
    n = len(U)
    s, el, dg, ot = U[:, 0], U[:, 1], U[:, 2], U[:, 4]
    cap = p["kappa"] * s * np.interp(dg, p["g_knots"], p["g"]) * (1 + np.interp(dg, [0.4, 0.75], p["b"]) * ot)
    top = np.minimum(p["PIN"], np.interp(dg, p["L_dg"], p["L_v"]))
    top = np.where(dg >= p["L_dg"][-1], p["PIN"], top)
    q = FL
    out = np.empty(n)
    act = dg >= p.get("dg_min", 0.0)
    for t in range(n):
        N = p["A0"] - np.interp(q, p["loss_q"], p["loss_v"]) + el[t] * np.interp(q, p["phi_q"], p["phi_v"])
        q = min(max(q + N - cap[t], FL), top[t])
        out[t] = q if act[t] else -np.inf
    return out


def U_of(actions):
    return np.array([[float(a[c]) for c in C] for a in actions])


if __name__ == "__main__":
    p = dict(P0)
    for a in sys.argv[1:]:
        k, v = a.split("=", 1)
        p[k] = json.loads(v)
    runs = le.load_runs("hospital_queue")
    sig = le.sigmas(runs)["queue"]
    base = "models/release/top5/R3/hospital_queue"
    tot = {"all": [0, 0, 0], "late": [0, 0, 0]}
    for r in runs:
        U = U_of(r["actions"])
        env = envelope(p, U)
        Qt = r["y"]["queue"]
        qb = le.predict(base, r)["queue"]
        qn = np.maximum(qb, env)
        viol = env - Qt
        print(f"{r['exp']:5s} max(env - truth) {viol.max():7.1f} at t{int(np.argmax(viol)) + 1}  n(env > truth+15) {int((viol > 15).sum()):4d}"
              f"  n(lifted) {int((qn > qb).sum()):4d}  mean lift {float((qn - qb).mean()):6.2f}")
        for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150)):
            sb = 1 / (1 + np.abs(qb - Qt) / sig); sn = 1 / (1 + np.abs(qn - Qt) / sig)
            tot[tag][0] += sb[m].sum(); tot[tag][1] += sn[m].sum(); tot[tag][2] += m.sum()
    for tag, (a, b, n) in tot.items():
        print(f"[{tag}] queue score base {a / n:.4f} new {b / n:.4f} delta {(b - a) / n:+.5f}  (system delta {(b - a) / n / 3:+.5f})")
