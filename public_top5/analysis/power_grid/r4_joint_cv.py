"""R4 power_grid: blocked CV of the st2-like JOINT L1 (3 outputs, all 8 phi columns, n=3, tau 300, no K) vs the
restricted load-only pd model, on the same folds as r4_load_restricted_cv.py. Makes the st2 comparison fair
(st2's own numbers there are in-sample). Load score only; frequency and renewable reported for the joint model.
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r4_joint_cv.py
"""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r4_load_restricted_fit as F  # noqa: E402

le = F.le
OBS = ["load", "frequency", "renewable_share"]


def dims(n, n_phi, n_obs):
    return [("nu", (n,), False), ("th", (n,), False), ("B", (n, n_phi), True), ("b", (n,), True),
            ("C", (n_obs, n), True), ("D", (n_obs, n_phi), False), ("d", (n_obs,), False), ("xbar", (n,), True)]


def init(data, n, n_phi, n_obs, tau_max, seed):
    rng = np.random.default_rng(seed)
    r_max = 1.0 - 1.0 / tau_max
    r = 1.0 - 1.0 / np.geomspace(2.0, 0.7 * tau_max, n)
    p = {"nu": np.log(r / r_max) - np.log1p(-r / r_max), "th": rng.uniform(-0.05, 0.05, n),
         "B": rng.normal(0, 1 / np.sqrt(n_phi), (n, n_phi)) + 0.1j * rng.normal(0, 1 / np.sqrt(n_phi), (n, n_phi)),
         "b": np.zeros(n, complex), "xbar": np.zeros(n, complex), "D": np.zeros((n_obs, n_phi)), "d": np.zeros(n_obs),
         "C": np.zeros((n_obs, n), complex)}
    lam = r_max * expit(p["nu"]) * np.exp(1j * p["th"])
    rows, ys = [], []
    for Phi, Yt, w in data:
        V = (Phi @ p["B"].T) * (1.0 - np.abs(lam))
        Z = np.column_stack([F.RT.filt(lam[j], V[:, j], 0.0) for j in range(n)])
        keep = w > 0
        rows.append(np.hstack([Z.real, -Z.imag, Phi, np.ones((len(Phi), 1))])[keep])
        ys.append(Yt[keep])
    X, Y = np.vstack(rows), np.vstack(ys)
    xs = X.std(axis=0) + 1e-9
    W = np.linalg.solve((X / xs).T @ (X / xs) + np.eye(X.shape[1]), (X / xs).T @ Y) / xs[:, None]
    p["C"] = (W[:n] + 1j * W[n:2 * n]).T
    p["D"] = W[2 * n:2 * n + n_phi].T
    p["d"] = W[-1]
    return p, r_max


def fit_joint(runs, tmax, n=3, tau_max=300.0, seeds=(0, 1, 2, 3, 4)):
    mu = [float(np.nanmean(np.concatenate([r["y"][o][r["t"] <= tmax] for r in runs]))) for o in OBS]
    sd = [float(np.nanstd(np.concatenate([r["y"][o][r["t"] <= tmax] for r in runs]))) for o in OBS]
    data, n_tot = [], 0.0
    for r in runs:
        m = (r["t"] <= tmax) & ~np.isnan(r["y"]["load"])
        last = int(np.nonzero(m)[0].max()) + 1
        w = (m * F.hw(np.arange(len(m))))[:last]
        Phi = F.RT.phi(F.MODEL, r["actions"][:last])
        Yt = np.column_stack([np.nan_to_num((r["y"][o][:last] - mu[i]) / sd[i]) for i, o in enumerate(OBS)])
        data.append((Phi, Yt, w))
        n_tot += w.sum()
    spec = dims(n, 8, 3)
    mem = []
    for s in seeds:
        p, r_max = init(data, n, 8, 3, tau_max, s)
        res = minimize(F.loss_grad, F.pack(p, spec), args=(data, spec, r_max, n_tot), jac=True, method="L-BFGS-B",
                       options={"maxiter": F.MAXITER, "maxfun": int(F.MAXITER * 1.5)})
        q = F.unpack(res.x, spec)
        q["lam"] = r_max * expit(q["nu"]) * np.exp(1j * q["th"])
        q["loss"] = float(res.fun)
        mem.append(q)
    med = np.median([m["loss"] for m in mem])
    return {"mu": mu, "sd": sd, "members": [m for m in mem if m["loss"] <= 2 * med]}


def predict_joint(fm, actions):
    Phi = F.RT.phi(F.MODEL, actions)
    outs = []
    for m in fm["members"]:
        V = (Phi @ m["B"].T + m["b"]) * (1.0 - np.abs(m["lam"]))
        Z = np.column_stack([F.RT.filt(m["lam"][j], V[:, j], m["xbar"][j]) for j in range(len(m["lam"]))])
        outs.append((Z @ m["C"].T).real + Phi @ m["D"].T + m["d"])
    Y = np.median(np.stack(outs), axis=0)
    return {o: fm["mu"][i] + fm["sd"][i] * Y[:, i] for i, o in enumerate(OBS)}


if __name__ == "__main__":
    runs = le.load_runs("power_grid")
    sig = le.sigmas(runs)
    folds = [("E103L", a, b) for a, b in [(1, 300), (301, 600), (601, 800), (801, 971), (972, 1150)]]
    folds += [(r["exp"], None, None) for r in runs if r["exp"] != "E103L"]
    acc = {"joint_load": [], "pd_load": [], "joint_freq": []}
    for exp, a, b in folds:
        train = []
        for r in runs:
            if r["exp"] == exp and a is None:
                continue
            if r["exp"] == exp:
                train.append(dict(r, y={k: np.where((r["t"] >= a) & (r["t"] <= b), np.nan, v) for k, v in r["y"].items()}))
            else:
                train.append(r)
        test = [r for r in runs if r["exp"] == exp][0]
        m = ~np.isnan(test["y"]["load"]) & (test["t"] <= 1150)
        if a is not None:
            m &= (test["t"] >= a) & (test["t"] <= b)
        fj = fit_joint(train, 1150)
        pj = predict_joint(fj, test["actions"])
        fp = F.fit(train, 1150, F.COLS["pd"])
        pp = F.predict(fp, test["actions"])
        sj = 1 / (1 + np.abs(pj["load"][m] - test["y"]["load"][m]) / sig["load"])
        sp = 1 / (1 + np.abs(pp[m] - test["y"]["load"][m]) / sig["load"])
        sf = 1 / (1 + np.abs(pj["frequency"][m] - test["y"]["frequency"][m]) / sig["frequency"])
        acc["joint_load"].append(sj); acc["pd_load"].append(sp); acc["joint_freq"].append(sf)
        print(f"{exp} {a}-{b} n{m.sum():4d} joint_load {sj.mean():.4f} pd_load {sp.mean():.4f} joint_freq {sf.mean():.4f}", flush=True)
    print("POOLED " + " ".join(f"{k} {np.mean(np.concatenate(v)):.4f}" for k, v in acc.items()))
    # OOS W1/W2 with the full-t<=1150 joint fit
    fj = fit_joint(runs, 1150)
    r = [x for x in runs if x["exp"] == "E103L"][0]
    pj = predict_joint(fj, r["actions"])
    for tag, m in (("W1", (r["t"] > 1150) & (r["t"] <= 1325)), ("W2", r["t"] > 1325)):
        print(tag, " ".join(f"{o} {np.mean(1 / (1 + np.abs(pj[o][m] - r['y'][o][m]) / sig[o])):.4f}" for o in OBS))
