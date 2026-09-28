"""R5 power_grid: frequency-only modal OE refit whose inputs are the st2 phi columns (subset) PLUS the pg_load_pd
demand-law load (standardised, as an exogenous input column) - "frequency law driven by the load law".
Train t <= 1150 (load column from the t <= 1150 pd fit, i.e. OOS on late rows), score in / W1 / W2 / short vs the
deployed R4 frequency. Variants: name=cols[+L]. Optionally --out writes a deploy fit (all rows, deploy pd load).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r5_freq_loadlaw_fit.py [variants] [--deploy OUT]
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_load_restricted_fit as F  # noqa: E402

le = F.le
R4 = "models/release/top5/R4/power_grid"
runs = le.load_runs("power_grid")
sf = le.sigmas(runs)["frequency"]
LMU, LSD = 101.1629623039118, 23.700207897292557


def phi_x(fm_load, actions, cols, use_l, lpath=None):
    Phi = F.RT.phi(F.MODEL, actions)[:, cols]
    if use_l:
        L = lpath if lpath is not None else F.predict(fm_load, actions)
        Phi = np.hstack([Phi, ((L - LMU) / LSD)[:, None]])
    return Phi


def fit(runs, tmax, cols, use_l, fm_load, n=3, tau_max=300.0, seeds=(0, 1, 2, 3, 4), lpaths=None):
    ys = np.concatenate([r["y"]["frequency"][r["t"] <= tmax] for r in runs])
    mu, sd = float(np.nanmean(ys)), float(np.nanstd(ys))
    data, n_tot = [], 0.0
    for r in runs:
        m = (r["t"] <= tmax) & ~np.isnan(r["y"]["frequency"])
        last = int(np.nonzero(m)[0].max()) + 1
        w = (m * F.hw(np.arange(len(m))))[:last]
        lp = lpaths[r["run_id"]] if lpaths else None
        Phi = phi_x(fm_load, r["actions"], cols, use_l, lp)[:last]
        Yt = np.nan_to_num((r["y"]["frequency"][:last] - mu) / sd)[:, None]
        data.append((Phi, Yt, w))
        n_tot += w.sum()
    spec = F.dims(n, data[0][0].shape[1])
    mem = []
    for s in seeds:
        p, r_max = F.init(data, n, data[0][0].shape[1], tau_max, s)
        res = minimize(F.loss_grad, F.pack(p, spec), args=(data, spec, r_max, n_tot), jac=True, method="L-BFGS-B",
                       options={"maxiter": F.MAXITER, "maxfun": int(F.MAXITER * 1.5)})
        q = F.unpack(res.x, spec)
        q["lam"] = r_max * expit(q["nu"]) * np.exp(1j * q["th"])
        q["loss"] = float(res.fun)
        mem.append(q)
    med = np.median([m["loss"] for m in mem])
    mem = [m for m in mem if m["loss"] <= 2 * med]
    return {"mu": mu, "sd": sd, "cols": cols, "use_l": use_l, "members": mem}


def predict(fm, fm_load, actions, lpath=None):
    Phi = phi_x(fm_load, actions, fm["cols"], fm["use_l"], lpath)
    outs = []
    for m in fm["members"]:
        V = (Phi @ m["B"].T + m["b"]) * (1.0 - np.abs(m["lam"]))
        Z = np.column_stack([F.RT.filt(m["lam"][j], V[:, j], m["xbar"][j]) for j in range(len(m["lam"]))])
        outs.append(((Z @ m["C"].T).real + Phi @ m["D"].T + m["d"])[:, 0])
    return fm["mu"] + fm["sd"] * np.median(np.stack(outs), axis=0)


VAR = {"full": (list(range(8)), False), "fullL": (list(range(8)), True), "pdiL": ([0, 1, 3, 4, 5, 7], True),
       "pdL": ([0, 1, 4, 5], True), "pdi": ([0, 1, 3, 4, 5, 7], False)}
if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    variants = args[0].split(",") if args else ["full", "fullL", "pdiL"]
    fl = F.fit(runs, 1150, F.COLS["pd"])
    base = {r["run_id"]: le.predict(R4, r)["frequency"] for r in runs}
    sels = {"in": lambda r: r["t"] <= 1150, "W1": lambda r: (r["t"] > 1150) & (r["t"] <= 1325), "W2": lambda r: r["t"] > 1325,
            "short": lambda r: np.full(r["T"], r["exp"] != "E103L")}
    for v in variants:
        cols, use_l = VAR[v]
        fm = fit(runs, 1150, cols, use_l, fl)
        line = v
        for tag, s in sels.items():
            a, b = [], []
            for r in runs:
                m = s(r) & ~np.isnan(r["y"]["frequency"])
                if not m.any():
                    continue
                y = r["y"]["frequency"][m]
                a.append(1 / (1 + np.abs(base[r["run_id"]][m] - y) / sf))
                b.append(1 / (1 + np.abs(predict(fm, fl, r["actions"])[m] - y) / sf))
            line += f" | {tag} R4 {np.mean(np.concatenate(a)):.4f} cand {np.mean(np.concatenate(b)):.4f}"
        print(line, "abs_lam", [np.abs(m["lam"]).round(3).tolist() for m in fm["members"]][:2], flush=True)
