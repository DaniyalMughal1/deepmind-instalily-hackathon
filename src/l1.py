"""L1: output-error state-space model in a contraction (modal) basis, gated against the best-known model (plan §6 L1).

  .venv/bin/python src/l1.py                 # all 10 -> models/<sys>/l1v0/, models/release/l1v0/, models/l1v0_summary.json
  .venv/bin/python src/l1.py --systems market
Model: see runtime/l1_predict.py (the training code predicts through that exact runtime, so parity is by construction).
Fit: full-rollout output error, pseudo-Huber on residuals standardized by the observable's training sd, ridge on
B/C/D/K, exact adjoint gradients (backprop through the linear recursion), L-BFGS; median over 5 seeds (members whose
training loss exceeds 2x the median are dropped). The initial-state input is clipped to the training initials' range.
Screen (src/gate.py): S1 out-of-run non-inferiority, S2 in-run, S3 = S1 again with seeds 5-9. Passing the screen only
earns a paired public A/B against the best-known score; the public result decides replacement.
"""
import argparse
import importlib.util
import json
import shutil
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate  # noqa: E402
import ledger  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from recipes import best_known_recipe, envelope, system_data  # noqa: E402

_spec = importlib.util.spec_from_file_location("l1rt", ROOT / "runtime" / "l1_predict.py")
RT1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RT1)

# One pre-specified config per system (no selection on the gate fold): per-control inputs, 3 modes, tau <= 300 (the
# time scale of the L2 v0 bank), initial-state map K only where the twin head showed y0 memory beyond 20 steps
# (static/compare_P2P3.json: max over observables of the twin-vs-pilot gap at t21-60 / t61-120 > 3 sigma_n).
Y0_MEMORY = {"epidemic", "market", "supply_chain", "wildlife", "reservoir", "social_contagion"}
SEEDS = (0, 1, 2, 3, 4)


ALT_SEEDS = (5, 6, 7, 8, 9)


def default_config(system):
    return {"input": "u", "K": system in Y0_MEMORY, "n": 3, "tau_max": 300.0}


DELTA = 1.0          # pseudo-Huber scale (standardized units)
GAMMA = 1e-3         # ridge weight on B, C, D, K
MAXITER = 4000


def horizon_weight(t):
    """Plan §6.2: weight by time since reset (reset transients are ~2.5% of the scored horizon)."""
    return np.where(t < 100, 0.25, np.where(t < 400, 0.5, 1.0))


def cfg_name(c):
    return f"{c['input']}-K{int(c['K'])}-n{c['n']}-tau{c['tau_max']:g}"


# ------------------------------------------------------------------ parameters
def dims(n, n_phi, n_obs):
    return [("nu", (n,), False), ("th", (n,), False), ("B", (n, n_phi), True), ("b", (n,), True),
            ("C", (n_obs, n), True), ("D", (n_obs, n_phi), False), ("d", (n_obs,), False),
            ("xbar", (n,), True), ("K", (n, n_obs), True)]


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


def sig(x):
    return expit(x)


def lam_of(p, r_max):
    return r_max * sig(p["nu"]) * np.exp(1j * p["th"])


# ------------------------------------------------------------------ loss and exact gradient
def loss_grad(theta, data, spec, r_max, n_tot, use_K=True):
    p = unpack(theta, spec)
    lam = lam_of(p, r_max)
    g = {name: np.zeros(shape, dtype=complex if c else float) for name, shape, c in spec}
    glam = np.zeros(len(lam), dtype=complex)
    total = 0.0
    rr = np.abs(lam)
    scale = 1.0 - rr
    gscale = np.zeros(len(lam))
    for Phi, Yt, s0, w in data:
        Uin = Phi @ p["B"].T + p["b"]
        V = Uin * scale
        z0 = p["xbar"] + p["K"] @ s0
        Z = np.column_stack([RT1.filt(lam[j], V[:, j], z0[j]) for j in range(len(lam))])
        R = (Z @ p["C"].T).real + Phi @ p["D"].T + p["d"] - Yt
        q = np.sqrt(1.0 + (R / DELTA) ** 2)
        total += float((w[:, None] * DELTA ** 2 * (q - 1.0)).sum())
        G = w[:, None] * R / q / n_tot                                  # dL/dyhat
        direct = G @ np.conj(p["C"])                                    # dL/dz_t (direct), packed Re + i Im
        mu = np.column_stack([RT1.filt(np.conj(lam[j]), direct[::-1, j], 0.0)[::-1] for j in range(len(lam))])
        Zprev = np.vstack([z0[None, :], Z[:-1]])
        glam += (mu * np.conj(Zprev)).sum(axis=0)
        g["B"] += (mu * scale).T @ Phi
        g["b"] += (mu * scale).sum(axis=0)
        gscale += (mu * np.conj(Uin)).real.sum(axis=0)
        g["C"] += G.T @ np.conj(Z)
        g["D"] += G.T @ Phi
        g["d"] += G.sum(axis=0)
        gz0 = np.conj(lam) * mu[0]
        g["xbar"] += gz0
        g["K"] += np.outer(gz0, s0)
    total /= n_tot
    for name in ("B", "C", "D", "K"):
        total += GAMMA * float(np.sum(np.abs(p[name]) ** 2))
        g[name] = g[name] + 2.0 * GAMMA * p[name]
    if not use_K:
        g["K"] = np.zeros_like(g["K"])                               # K stays at its initial 0
    sg = sig(p["nu"])
    rot = glam * np.exp(-1j * p["th"])
    g["nu"] = (rot.real - gscale) * r_max * sg * (1.0 - sg)          # d|lam|: transition path minus input scaling
    g["th"] = r_max * sg * rot.imag
    return total, pack(g, spec)


# ------------------------------------------------------------------ fitting
def meta_model(sd, cfg):
    b = sd["base"]
    return {"controls": b["controls"], "r": b["r"], "p": b["p"], "u_lo": b["u_lo"], "u_hi": b["u_hi"],
            "period": sd["period"], "obs_names": sd["obs"], "y0_mu": b["y0_mu"], "y0_sd": b["y0_sd"]}


def build_data(sd, train, mm, mu, sdv):
    data, n_tot = [], 0.0
    for run, mask in train:
        w = np.ones(len(run["actions"])) if mask is None else mask.astype(float)
        w = w * horizon_weight(np.arange(len(w)))
        last = int(np.nonzero(w)[0].max()) + 1                     # causal: nothing after the last weighted row matters
        Phi = RT1.phi(mm, run["actions"][:last])
        Yt = np.column_stack([(run["y"][o][:last] - mu[i]) / sdv[i] for i, o in enumerate(sd["obs"])])
        data.append((Phi, Yt, RT1.s0_vec(mm, run["initial"]), w[:last]))
        n_tot += w[:last].sum()
    return data, n_tot


def init_params(data, n, n_phi, n_obs, tau_max, seed):
    rng = np.random.default_rng(seed)
    r_max = 1.0 - 1.0 / tau_max
    tau = np.geomspace(2.0, 0.7 * tau_max, n)
    r = 1.0 - 1.0 / tau
    p = {"nu": np.log(r / r_max) - np.log1p(-r / r_max), "th": rng.uniform(-0.05, 0.05, n),
         "B": rng.normal(0, 1 / np.sqrt(n_phi), (n, n_phi)) + 0.1j * rng.normal(0, 1 / np.sqrt(n_phi), (n, n_phi)),
         "b": np.zeros(n, complex), "xbar": np.zeros(n, complex), "K": np.zeros((n, n_obs), complex),
         "D": np.zeros((n_obs, n_phi)), "d": np.zeros(n_obs), "C": np.zeros((n_obs, n), complex)}
    lam = r_max * sig(p["nu"]) * np.exp(1j * p["th"])
    rows, ys = [], []
    for Phi, Yt, s0, w in data:                                      # least-squares readout for the initial states
        V = (Phi @ p["B"].T) * (1.0 - np.abs(lam))
        Z = np.column_stack([RT1.filt(lam[j], V[:, j], 0.0) for j in range(n)])
        keep = w > 0
        rows.append(np.hstack([Z.real, -Z.imag, Phi, np.ones((len(Phi), 1))])[keep])
        ys.append(Yt[keep])
    X, Y = np.vstack(rows), np.vstack(ys)
    xs = X.std(axis=0) + 1e-9
    W = np.linalg.solve((X / xs).T @ (X / xs) + 1.0 * np.eye(X.shape[1]), (X / xs).T @ Y) / xs[:, None]
    p["C"] = (W[:n] + 1j * W[n:2 * n]).T
    p["D"] = W[2 * n:2 * n + n_phi].T
    p["d"] = W[-1]
    return p, r_max


def fit_member(data, n_tot, n, n_phi, n_obs, tau_max, seed, use_K):
    spec = dims(n, n_phi, n_obs)
    p, r_max = init_params(data, n, n_phi, n_obs, tau_max, seed)
    res = minimize(loss_grad, pack(p, spec), args=(data, spec, r_max, n_tot, use_K), jac=True, method="L-BFGS-B",
                   options={"maxiter": MAXITER, "maxfun": int(MAXITER * 1.5)})
    q = unpack(res.x, spec)
    lam = lam_of(q, r_max)
    d = {"lam_re": lam.real.tolist(), "lam_im": lam.imag.tolist()}
    for k in ("B", "b", "xbar", "K", "C"):
        d[k + "_re"], d[k + "_im"] = q[k].real.tolist(), q[k].imag.tolist()
    d.update(D=q["D"].tolist(), d=q["d"].tolist(), loss=float(res.fun), nit=int(res.nit))
    return d


def fit_model(sd, train, cfg, seeds=SEEDS):
    n, tau_max = cfg["n"], cfg["tau_max"]
    mm = meta_model(sd, cfg)
    ys = {o: np.concatenate([r["y"][o] if m is None else r["y"][o][m] for r, m in train]) for o in sd["obs"]}
    mu = [float(ys[o].mean()) for o in sd["obs"]]
    sdv = [float(ys[o].std()) or 1.0 for o in sd["obs"]]
    s0s = np.array([RT1.s0_vec(mm, r["initial"]) for r, _ in train])
    mm["s0_lo"], mm["s0_hi"] = s0s.min(axis=0).tolist(), s0s.max(axis=0).tolist()
    data, n_tot = build_data(sd, train, mm, mu, sdv)
    n_phi = data[0][0].shape[1]
    fitted = [fit_member(data, n_tot, n, n_phi, len(sd["obs"]), tau_max, s, cfg["K"]) for s in seeds]
    med = float(np.median([m["loss"] for m in fitted]))
    members = [m for m in fitted if m["loss"] <= 2.0 * med]          # drop failed fits (loss > 2x median)
    obs = {}
    for i, o in enumerate(sd["obs"]):
        lo, hi = envelope(o, ys[o])
        obs[o] = {"mu": mu[i], "sd": sdv[i], "lo": lo, "hi": hi, "sigma": sd["sigma"][o]}
    return {**mm, "version": "l1v0", "system": sd["system"], "arch": "l1_modal_oe", "config": cfg,
            "members": members, "dropped_members": len(fitted) - len(members), "obs": obs}


class L1Recipe:
    def __init__(self, cfg, name=None, seeds=SEEDS):
        self.cfg, self.seeds, self._memo = cfg, seeds, {}
        self.name = name or f"l1:{cfg_name(cfg)}:s{seeds[0]}"

    def fit(self, sd, train):
        key = tuple((r["tag"], -1 if m is None else int(m.sum())) for r, m in train)
        if key not in self._memo:
            self._memo[key] = json.loads(json.dumps(fit_model(sd, train, self.cfg, self.seeds)))   # = the export
        model = self._memo[key]
        return lambda run: RT1.forecast(model, run["actions"], run["initial"])


# ------------------------------------------------------------------ per system
def run_system(args):
    system = args
    meta = load()[system]
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    sd = system_data(system, meta, census)
    cfg = default_config(system)
    inc = best_known_recipe(system)
    rec = gate.judge(sd, L1Recipe(cfg), inc, cand_alt=L1Recipe(cfg, seeds=ALT_SEEDS))
    final = fit_model(sd, [(r, None) for r in sd["runs"]], cfg)
    d = ROOT / "models" / system / "l1v0"
    d.mkdir(parents=True, exist_ok=True)
    (d / "model.json").write_text(json.dumps(final))
    shutil.copy(ROOT / "runtime" / "l1_predict.py", d / "predict.py")
    metrics = {"config": cfg, "incumbent": inc.name, "screen": rec, "dropped_members": final["dropped_members"],
               "fit": [{"loss": m["loss"], "nit": m["nit"]} for m in final["members"]],
               "max_abs_lam": float(max(abs(complex(a, b)) for m in final["members"] for a, b in zip(m["lam_re"], m["lam_im"])))}
    (d / "metrics.json").write_text(json.dumps(metrics, indent=1))
    rd = ROOT / "models" / "release" / "l1v0" / system
    if rd.exists():
        ledger.guard_release_dir(rd)
        shutil.rmtree(rd)
    shutil.copytree(d, rd, ignore=shutil.ignore_patterns("metrics.json"))
    return system, metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--systems", default=",".join(SYSTEMS))
    ap.add_argument("--procs", type=int, default=5)
    args = ap.parse_args()
    systems = args.systems.split(",")
    with Pool(min(args.procs, len(systems))) as pool:
        results = dict(pool.map(run_system, systems))
    summary_path = ROOT / "models" / "l1v0_summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    summary.update(results)
    summary_path.write_text(json.dumps(summary, indent=1))
    for s in systems:
        m = results[s]
        g = m["screen"]
        print(f"{s:17s} {cfg_name(m['config']):18s} vs {m['incumbent']:22s} | S1 {g['gain_hol']:+.3f} (alt seeds {g['gain_hol_alt_seeds']:+.3f}, "
              f"unweighted {g['gain_hol_unweighted']:+.3f}, extrap {g['gain_extrap']:+.3f}, P {g['p_within_run']:.2f}) S2 {g['gain_fc']:+.3f} | "
              f"{'SCREEN PASS -> public A/B' if g['screen_pass'] else 'screen fail'} {'; '.join(g['fails'])} | dropped {m['dropped_members']}")


if __name__ == "__main__":
    main()
