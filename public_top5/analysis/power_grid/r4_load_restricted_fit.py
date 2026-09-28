"""R4 power_grid: load-only L1 (modal OE) refit with a physically restricted input set.

Question: st2's load channel carries interconnector / charging couplings that W2 (out of sample, t 1326-1420) says are
spurious (true load flat at 92-94 while ic goes .288 -> .1 -> 0 -> .2; st2 drops to 82.6). Does a load model driven
only by price (the TCL thermostat input) [+ dispatch] fit as well in-sample and better out of sample?
Fit = src/l1.py's loss (pseudo-Huber, ridge, horizon weights, adjoint gradient, L-BFGS), copied here read-only with
n_obs = 1 and a column subset of the st2 phi. Train on t <= 1150 (st2's own training rows) and score W1 / W2 (OOS).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r4_load_restricted_fit.py [--all] [--out f.json]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

BASE = "models/release/top5/R3/power_grid"
RT = le.load(BASE)
MODEL = json.loads((ROOT / BASE / "model.json").read_text())
DELTA, GAMMA, MAXITER = 1.0, 1e-3, 4000
COLS = {"p": [0, 4], "pd": [0, 1, 4, 5], "pdc": [0, 1, 2, 4, 5, 6], "full": list(range(8))}


def hw(t):
    return np.where(t < 100, 0.25, np.where(t < 400, 0.5, 1.0))


def dims(n, n_phi):
    return [("nu", (n,), False), ("th", (n,), False), ("B", (n, n_phi), True), ("b", (n,), True),
            ("C", (1, n), True), ("D", (1, n_phi), False), ("d", (1,), False), ("xbar", (n,), True)]


def unpack(theta, spec):
    out, i = {}, 0
    for name, shape, cplx in spec:
        k = int(np.prod(shape))
        if cplx:
            out[name] = theta[i:i + k].reshape(shape) + 1j * theta[i + k:i + 2 * k].reshape(shape)
            i += 2 * k
        else:
            out[name] = theta[i:i + k].reshape(shape)
            i += k
    return out


def pack(p, spec):
    parts = []
    for name, _, cplx in spec:
        v = np.asarray(p[name])
        parts += [v.real.ravel(), v.imag.ravel()] if cplx else [v.real.ravel()]
    return np.concatenate(parts)


def loss_grad(theta, data, spec, r_max, n_tot):
    p = unpack(theta, spec)
    lam = r_max * expit(p["nu"]) * np.exp(1j * p["th"])
    g = {name: np.zeros(shape, dtype=complex if c else float) for name, shape, c in spec}
    glam = np.zeros(len(lam), dtype=complex)
    total, scale = 0.0, 1.0 - np.abs(lam)
    gscale = np.zeros(len(lam))
    for Phi, Yt, w in data:
        Uin = Phi @ p["B"].T + p["b"]
        V = Uin * scale
        z0 = p["xbar"]
        Z = np.column_stack([RT.filt(lam[j], V[:, j], z0[j]) for j in range(len(lam))])
        R = (Z @ p["C"].T).real + Phi @ p["D"].T + p["d"] - Yt
        q = np.sqrt(1.0 + (R / DELTA) ** 2)
        total += float((w[:, None] * DELTA ** 2 * (q - 1.0)).sum())
        G = w[:, None] * R / q / n_tot
        direct = G @ np.conj(p["C"])
        mu = np.column_stack([RT.filt(np.conj(lam[j]), direct[::-1, j], 0.0)[::-1] for j in range(len(lam))])
        Zprev = np.vstack([z0[None, :], Z[:-1]])
        glam += (mu * np.conj(Zprev)).sum(axis=0)
        g["B"] += (mu * scale).T @ Phi
        g["b"] += (mu * scale).sum(axis=0)
        gscale += (mu * np.conj(Uin)).real.sum(axis=0)
        g["C"] += G.T @ np.conj(Z)
        g["D"] += G.T @ Phi
        g["d"] += G.sum(axis=0)
        g["xbar"] += np.conj(lam) * mu[0]
    total /= n_tot
    for name in ("B", "C", "D"):
        total += GAMMA * float(np.sum(np.abs(p[name]) ** 2))
        g[name] = g[name] + 2.0 * GAMMA * p[name]
    sg = expit(p["nu"])
    rot = glam * np.exp(-1j * p["th"])
    g["nu"] = (rot.real - gscale) * r_max * sg * (1.0 - sg)
    g["th"] = r_max * sg * rot.imag
    return total, pack(g, spec)


def init(data, n, n_phi, tau_max, seed):
    rng = np.random.default_rng(seed)
    r_max = 1.0 - 1.0 / tau_max
    r = 1.0 - 1.0 / np.geomspace(2.0, 0.7 * tau_max, n)
    p = {"nu": np.log(r / r_max) - np.log1p(-r / r_max), "th": rng.uniform(-0.05, 0.05, n),
         "B": rng.normal(0, 1 / np.sqrt(n_phi), (n, n_phi)) + 0.1j * rng.normal(0, 1 / np.sqrt(n_phi), (n, n_phi)),
         "b": np.zeros(n, complex), "xbar": np.zeros(n, complex), "D": np.zeros((1, n_phi)), "d": np.zeros(1),
         "C": np.zeros((1, n), complex)}
    lam = r_max * expit(p["nu"]) * np.exp(1j * p["th"])
    rows, ys = [], []
    for Phi, Yt, w in data:
        V = (Phi @ p["B"].T) * (1.0 - np.abs(lam))
        Z = np.column_stack([RT.filt(lam[j], V[:, j], 0.0) for j in range(n)])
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


def fit(runs, tmax, cols, n=3, tau_max=300.0, seeds=(0, 1, 2, 3, 4)):
    ys = np.concatenate([r["y"]["load"][r["t"] <= tmax] for r in runs])
    mu, sd = float(np.nanmean(ys)), float(np.nanstd(ys))
    data, n_tot = [], 0.0
    for r in runs:
        m = (r["t"] <= tmax) & ~np.isnan(r["y"]["load"])
        last = int(np.nonzero(m)[0].max()) + 1
        w = (m * hw(np.arange(len(m))))[:last]
        Phi = RT.phi(MODEL, r["actions"][:last])[:, cols]
        Yt = np.nan_to_num((r["y"]["load"][:last] - mu) / sd)[:, None]
        data.append((Phi, Yt, w))
        n_tot += w.sum()
    spec = dims(n, len(cols))
    mem = []
    for s in seeds:
        p, r_max = init(data, n, len(cols), tau_max, s)
        res = minimize(loss_grad, pack(p, spec), args=(data, spec, r_max, n_tot), jac=True, method="L-BFGS-B",
                       options={"maxiter": MAXITER, "maxfun": int(MAXITER * 1.5)})
        q = unpack(res.x, spec)
        q["lam"] = r_max * expit(q["nu"]) * np.exp(1j * q["th"])
        q["loss"] = float(res.fun)
        mem.append(q)
    med = np.median([m["loss"] for m in mem])
    mem = [m for m in mem if m["loss"] <= 2 * med]
    return {"mu": mu, "sd": sd, "cols": cols, "members": mem}


def predict(fm, actions):
    Phi = RT.phi(MODEL, actions)[:, fm["cols"]]
    outs = []
    for m in fm["members"]:
        V = (Phi @ m["B"].T + m["b"]) * (1.0 - np.abs(m["lam"]))
        Z = np.column_stack([RT.filt(m["lam"][j], V[:, j], m["xbar"][j]) for j in range(len(m["lam"]))])
        outs.append(((Z @ m["C"].T).real + Phi @ m["D"].T + m["d"])[:, 0])
    return fm["mu"] + fm["sd"] * np.median(np.stack(outs), axis=0)


def export(fm):
    return {"mu": fm["mu"], "sd": fm["sd"], "cols": fm["cols"],
            "members": [{"lam_re": m["lam"].real.tolist(), "lam_im": m["lam"].imag.tolist(),
                         "B_re": m["B"].real.tolist(), "B_im": m["B"].imag.tolist(),
                         "b_re": m["b"].real.tolist(), "b_im": m["b"].imag.tolist(),
                         "xbar_re": m["xbar"].real.tolist(), "xbar_im": m["xbar"].imag.tolist(),
                         "C_re": m["C"].real.tolist(), "C_im": m["C"].imag.tolist(),
                         "D": m["D"].tolist(), "d": m["d"].tolist(), "loss": m["loss"]} for m in fm["members"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="p,pd,pdc,full")
    ap.add_argument("--tmax", type=int, default=1150)
    ap.add_argument("--out")
    a = ap.parse_args()
    runs = le.load_runs("power_grid")
    sig = le.sigmas(runs)["load"]
    base = {r["run_id"]: le.predict(BASE, r)["load"] for r in runs}
    res = {}
    for v in a.variants.split(","):
        fm = fit(runs, a.tmax, COLS[v])
        row = {}
        acc = {"in": [[], []], "W1": [[], []], "W2": [[], []]}
        for r in runs:
            y = r["y"]["load"]
            pb, pv = base[r["run_id"]], predict(fm, r["actions"])
            ok = ~np.isnan(y)
            for tag, m in (("in", r["t"] <= a.tmax), ("W1", (r["t"] > 1150) & (r["t"] <= 1325)), ("W2", r["t"] > 1325)):
                mm = ok & m
                acc[tag][0].append(1 / (1 + np.abs(pb[mm] - y[mm]) / sig))
                acc[tag][1].append(1 / (1 + np.abs(pv[mm] - y[mm]) / sig))
            row[r["exp"]] = round(float(np.mean(1 / (1 + np.abs(pv[ok] - y[ok]) / sig)) - np.mean(1 / (1 + np.abs(pb[ok] - y[ok]) / sig))), 4)
        summ = {k: {"n": int(sum(len(x) for x in v2[0])), "st2": round(float(np.mean(np.concatenate(v2[0]))), 4) if sum(len(x) for x in v2[0]) else None,
                    "cand": round(float(np.mean(np.concatenate(v2[1]))), 4) if sum(len(x) for x in v2[1]) else None} for k, v2 in acc.items()}
        lams = [np.abs(m["lam"]).round(4).tolist() for m in fm["members"]]
        res[v] = {"summary": summ, "per_run_delta": row, "abs_lam": lams, "fit": export(fm)}
        sys.stdout.write(json.dumps({v: {"summary": summ, "per_run_delta": row, "abs_lam": lams}}) + "\n")
        sys.stdout.flush()
    if a.out:
        Path(a.out).write_text(json.dumps(res))


if __name__ == "__main__":
    main()
