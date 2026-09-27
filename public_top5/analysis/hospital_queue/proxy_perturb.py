"""Robustness of dglevel / blend / c=0.36 vs R1 in perturbed H_cap worlds (truth law params differ from the candidate's).
Uses proxy_cache_50.npz (st4 outputs on 200 category-mimic episodes)."""
import itertools
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FL = 22.66386785888851
z = np.load(HERE / "proxy_cache_50.npz")
Q, W, DG, FQ, FW = z["Q"], z["W"], z["DG"], z["FQ"], z["FW"]
SIG = {"wait_time": 26.660067518719515, "queue": 101.22284839836898}
F = np.clip((0.4 - DG) / 0.3, 0, 1)


def dgl(L1=158.6, L2=207.25, L3=315.0, tdn=20.0, tup=48.0):
    """Vectorised dglevel.apply over episodes (same rules)."""
    n_ep, n = Q.shape
    q, w = Q.copy(), W.copy()
    Z = np.full(n_ep, np.inf)
    for t in range(n):
        d = DG[:, t]
        act = d < 0.4
        L = np.interp(d, [0.1, 0.25, 0.4], [L1, L2, L3])
        entry = act & ~np.isfinite(Z)
        Z = np.where(entry, np.maximum(Q[:, t], L), Z)
        Zr = np.where(L < Z, Z + (L - Z) / tdn, Z + (L - Z) / tup)
        Z = np.where(act, Zr, np.inf)
        cap = act & (Q[:, t] > Z)
        q[:, t] = np.where(cap, Z, Q[:, t])
        ratio = np.where(Q[:, t] > FL + 1e-9, np.maximum(Z - FL, 0) / np.maximum(Q[:, t] - FL, 1e-9), 1.0)
        w[:, t] = np.where(cap, W[:, t] * ratio, W[:, t])
    return {"queue": q, "wait_time": w}


rng = np.random.default_rng(11)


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
    return sum(float(np.mean(1 / (1 + np.abs(pred[o] - truth[o] + sb * SIG[o] * NOISE[o]) / SIG[o])))
               for o in ("queue", "wait_time")) / 3.0


cand = {"c0": knob(0.0), "c0.36": knob(0.36), "c0.45": knob(0.45), "c0.65": knob(0.65), "dglevel": dgl()}
k45 = cand["c0.45"]
cand["blend0.5"] = {o: 0.5 * k45[o] + 0.5 * cand["dglevel"][o] for o in k45}
cand["blend0.3"] = {o: 0.7 * k45[o] + 0.3 * cand["dglevel"][o] for o in k45}
rows = []
grid = [dict(L1=a, L2=b, tdn=c, tup=d) for a, b, c, d in itertools.product((135.0, 158.6, 180.0), (185.0, 207.25, 230.0),
                                                                            (8.0, 20.0, 40.0), (24.0, 96.0))]
for g in grid:
    T = dgl(**g)
    for sb in (0.5, 0.6):
        s = {k: score(v, T, sb) for k, v in cand.items()}
        d1, d2 = s["c0.45"] - s["c0"], s["c0.65"] - s["c0.45"]
        rows.append(dict(g, sb=sb, d1=round(d1, 4), d2=round(d2, 4), fit=round(abs(d1 - 0.0071) + abs(d2 + 0.0047), 4),
                         **{k: round(s[k] - s["c0.45"], 4) for k in ("c0.36", "dglevel", "blend0.5", "blend0.3")}))
rows.sort(key=lambda r: r["fit"])
good = [r for r in rows if r["fit"] <= 0.003]
summ = {k: (round(float(np.mean([r[k] for r in good])), 4), round(float(np.min([r[k] for r in good])), 4),
            round(float(np.max([r[k] for r in good])), 4)) for k in ("c0.36", "dglevel", "blend0.5", "blend0.3")} if good else {}
sys.stdout.write(json.dumps({"n_worlds": len(rows), "n_fit_le_0.003": len(good), "mean_min_max_vs_R1_over_fitting": summ,
                             "top": rows[:12], "all_mean": {k: round(float(np.mean([r[k] for r in rows])), 4)
                                                            for k in ("c0.36", "dglevel", "blend0.5", "blend0.3")}}, indent=1) + "\n")
