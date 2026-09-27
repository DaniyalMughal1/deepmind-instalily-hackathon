"""Public-proxy calibration on category-mimic schedules (model-only; no real truth).

Two truth families on dg<0.4 rows (queue, wait; discharges identical for every candidate so they drop out):
  H: truth = st4 + phi * (dglevel(st4) - st4)             (H_cap level law, partially true)
  K: truth = st4 * (1 - cstar * f(dg))                    (knob-shaped truth)
plus a shared AR(1) baseline error of size s_b * sigma on every row. Fit (phi or cstar, s_b) to the public R1/R2 knob
results (c 0 -> 0.45: +0.0071; 0.45 -> 0.65: -0.0047), then score other candidates under the fitted worlds."""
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
import mimic  # noqa: E402

SIG = {"wait_time": 26.660067518719515, "queue": 101.22284839836898}
N_PER = int(sys.argv[1]) if len(sys.argv) > 1 else 25
cache = HERE / f"proxy_cache_{N_PER}.npz"
if cache.exists():
    z = np.load(cache)
    Q, W, DG, FQ, FW = z["Q"], z["W"], z["DG"], z["FQ"], z["FW"]
else:
    st4 = le.load("models/release/st4/hospital_queue")
    Q, W, DG, FQ, FW = [], [], [], [], []
    for kind, init, acts in mimic.bank(N_PER):
        a = st4.predict(dict(init), list(acts), {})
        q = np.array([x["queue"] for x in a]); w = np.array([x["wait_time"] for x in a])
        dg = mimic.U_of(acts)[:, 2]
        fq, fw = dglevel.apply(q, w, dg)
        Q.append(q); W.append(w); DG.append(dg); FQ.append(fq); FW.append(fw)
    Q, W, DG, FQ, FW = map(np.array, (Q, W, DG, FQ, FW))
    np.savez(cache, Q=Q, W=W, DG=DG, FQ=FQ, FW=FW)
F = np.clip((0.4 - DG) / 0.3, 0, 1)
rng = np.random.default_rng(7)


def ar1(shape, rho=0.995):
    e = rng.standard_normal(shape)
    out = np.empty(shape)
    out[:, 0] = e[:, 0]
    for t in range(1, shape[1]):
        out[:, t] = rho * out[:, t - 1] + np.sqrt(1 - rho * rho) * e[:, t]
    return out


NOISE = {"queue": ar1(Q.shape), "wait_time": ar1(Q.shape)}


def knob(c):
    return {"queue": Q * (1 - c * F), "wait_time": W * (1 - c * F)}


def score(pred, truth, sb):
    s = 0.0
    for o in ("queue", "wait_time"):
        e = pred[o] - truth[o] + sb * SIG[o] * NOISE[o]
        s += float(np.mean(1 / (1 + np.abs(e) / SIG[o])))
    return s / 3.0          # per all-observable mean (discharges identical across candidates)


def world(fam, par):
    if fam == "H":
        return {"queue": Q + par * (FQ - Q), "wait_time": W + par * (FW - W)}
    return {"queue": Q * (1 - par * F), "wait_time": W * (1 - par * F)}


cands = {"c0": knob(0.0), "c0.36": knob(0.36), "c0.40": knob(0.40), "c0.45": knob(0.45), "c0.65": knob(0.65),
         "dglevel": {"queue": FQ, "wait_time": FW}}
for wb in (0.3, 0.5):
    k = knob(0.45)
    cands[f"blend{wb}"] = {o: (1 - wb) * k[o] + wb * {"queue": FQ, "wait_time": FW}[o] for o in k}
ALT = HERE / f"proxy_alt_{N_PER}.npz"
if ALT.exists():
    za = np.load(ALT)
    AQ, AW = za["AQ"], za["AW"]
else:
    AQ = np.empty_like(Q); AW = np.empty_like(W)
    for i in range(len(Q)):
        AQ[i], AW[i] = dglevel.apply(Q[i], W[i], DG[i], L2=220.0, tau_dn=25.0, tau_up=72.0)
    np.savez(ALT, AQ=AQ, AW=AW)
cands["dglevel_localbest"] = {"queue": AQ, "wait_time": AW}
cands["dglevel_queue_only"] = {"queue": FQ, "wait_time": W * (1 - 0.45 * F)}
out = {"n_eps": int(Q.shape[0]), "share_low": float((DG < 0.4).mean()), "worlds": []}
for fam, grid in (("H", (0.6, 0.8, 0.9, 1.0, 1.1)), ("K", (0.3, 0.33, 0.36, 0.4, 0.45))):
    for par in grid:
        T = world(fam, par)
        for sb in (0.3, 0.4, 0.5, 0.6, 0.8):
            s = {k: score(v, T, sb) for k, v in cands.items()}
            d1, d2 = s["c0.45"] - s["c0"], s["c0.65"] - s["c0.45"]
            out["worlds"].append({"fam": fam, "par": par, "sb": sb, "d(0->.45)": round(d1, 4), "d(.45->.65)": round(d2, 4),
                                  "fit_err": round(abs(d1 - 0.0071) + abs(d2 + 0.0047), 4),
                                  "vs_R1": {k: round(v - s["c0.45"], 4) for k, v in s.items() if k != "c0.45"}})
out["worlds"].sort(key=lambda x: x["fit_err"])
sys.stdout.write(json.dumps(out, indent=1) + "\n")
