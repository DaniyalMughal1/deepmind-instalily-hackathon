"""L2 v1: per-control filter bank (+ y0 terms where they help) fitted on ALL runs; compared with the v0
corridor model and persistence on identical folds (plan §6 L2, §7 validation).

  .venv/bin/python src/l2v1.py             # -> models/<sys>/l2v1/, models/release/l2v1/, models/l2v1_summary.json
Folds per system:
  forward-chaining  train = short runs + long run[:k]; forecast the long run from reset; score [k:], k = 400/700/1000
  leave-one-run-out each short run (pilot, contrast arms / sweep) held out; train on everything else (incl. long run)
Score = mean 1/(1+|e|/sigma), sigma = std of the observable over all runs (fixed). Configs per observable
(y0 terms on/off x PCA-quadratic on/off x ridge alpha) chosen on the fold mean; v0 gets the same treatment.
Promotion (plan §6/§7): mean fold gain >= 0.01 and bootstrap P(gain > 0) >= 0.8.
"""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import DATA, read_jsonl  # noqa: E402
import ledger  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402

_spec = importlib.util.spec_from_file_location("l2rt", ROOT / "runtime" / "l2_predict.py")
RT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RT)

RATIO_OBS = {"renewable_share", "win_rate", "quality"}
ALPHAS = (1.0, 10.0, 100.0, 1000.0)
V0_ALPHAS = (1.0, 10.0, 100.0)
PERIOD = {"reservoir": 67.76}
FC_CUTS = (400, 700, 1000)
N_PC = 8


def load_runs(system):
    runs = []
    for wal in sorted((DATA / "runs" / system).glob("*.jsonl")):
        log = read_jsonl(wal)
        head = next((r for r in log if r["kind"] == "header"), None)
        if not head or head.get("exp_id") == "API" or "actions" not in head:
            continue
        oks = sorted((r for r in log if r["kind"] == "ok"), key=lambda r: r["t"])
        if len(oks) != len(head["actions"]):
            continue
        runs.append({"tag": head["exp_id"], "actions": head["actions"], "initial": head["initial"],
                     "y": {o: np.array([float(r["observation"][o]) for r in oks]) for o in head["initial"]}})
    return runs


def base_model(system, meta, census):
    controls = meta["controls"]
    lo = [meta["bounds"][c][0] for c in controls]
    hi = [meta["bounds"][c][1] for c in controls]
    pre_raw = dict(meta["r"])
    if system == "power_grid":
        pre_raw["price_signal"] = 0.8          # brief: reset population is stationary at reference price 0.8
    pre = [(pre_raw[c] - l) / (h - l) for c, l, h in zip(controls, lo, hi)]
    st = census[system]["stats"]
    return {"mode": "per_control", "controls": controls, "r": meta["r"], "p": meta["p"], "u_lo": lo, "u_hi": hi,
            "prehistory": pre, "period": PERIOD.get(system),
            "y0_obs": meta["observables"], "y0_mu": [st[o]["mean"] for o in meta["observables"]],
            "y0_sd": [max(st[o]["sd"], 1e-9) for o in meta["observables"]]}


def design_v1(model, run, n=None, clip=None):
    acts = run["actions"][:n] if n else run["actions"]
    m = dict(model)
    if clip is not None:
        m["clip_min"], m["clip_max"] = clip
    X, raw = RT.features_v1(acts, run["initial"], m, clip=clip is not None)
    return X, raw


def block_index(model, X_width):
    """Column indices of the y0 block (so a config can switch it off)."""
    m = len(model["controls"])
    k, kd = len(RT.V1_TAUS), len(RT.V1_DTAUS)
    n_pairs = len(RT.V1_PAIR_TAUS) * (m * (m - 1) // 2)
    start = m * k + m * kd + n_pairs + len(RT.RESET_TAUS)
    n_y0 = len(model["y0_obs"]) * (len(RT.V1_Y0_TAUS) + 1)
    y0 = list(range(start, start + n_y0))
    return [c for c in range(X_width) if c not in y0], list(range(X_width))


def ridge(X, y, alpha, n_pc=0):
    mu, sd = X.mean(axis=0), X.std(axis=0)
    keep = sd > 1e-9
    Z = (X[:, keep] - mu[keep]) / sd[keep]
    fit = {"keep": keep, "mu": mu[keep], "sd": sd[keep], "pca": None}
    if n_pc:
        _, _, Vt = np.linalg.svd(Z - Z.mean(axis=0), full_matrices=False)
        W = Vt[: min(n_pc, Vt.shape[0])].T
        P = Z @ W
        q = np.column_stack([P[:, i] * P[:, j] for i in range(P.shape[1]) for j in range(i, P.shape[1])])
        q_mu, q_sd = q.mean(axis=0), np.maximum(q.std(axis=0), 1e-9)
        Z = np.hstack([Z, (q - q_mu) / q_sd])
        fit.update(pca=W, q_mu=q_mu, q_sd=q_sd)
    beta = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    fit.update(beta=beta, intercept=float(y.mean()))
    return fit


def ridge_apply(fit, X):
    Z = (X[:, fit["keep"]] - fit["mu"]) / fit["sd"]
    if fit["pca"] is not None:
        P = Z @ fit["pca"]
        q = np.column_stack([P[:, i] * P[:, j] for i in range(P.shape[1]) for j in range(i, P.shape[1])])
        Z = np.hstack([Z, (q - fit["q_mu"]) / fit["q_sd"]])
    return fit["intercept"] + Z @ fit["beta"]


def s_score(pred, truth, sigma):
    return float(np.mean(1.0 / (1.0 + np.abs(pred - truth) / sigma)))


def folds(runs):
    long = next(r for r in runs if r["tag"].startswith("E103"))
    short = [r for r in runs if r is not long]
    out = [("fc", k, short + [{**long, "actions": long["actions"][:k], "y": {o: v[:k] for o, v in long["y"].items()}}], long, k)
           for k in FC_CUTS]
    out += [("loro", r["tag"], [x for x in runs if x is not r], r, 0) for r in short]
    return out


def evaluate_system(system, meta, census):
    runs = load_runs(system)
    obs = meta["observables"]
    sigma = {o: float(np.std(np.concatenate([r["y"][o] for r in runs]))) or 1.0 for o in obs}
    model = base_model(system, meta, census)
    F = folds(runs)
    # v1 configs: (y0 on/off) x (pcq on/off) x alpha ; v0 configs: (lin/int) x alpha
    cfg_v1 = [(y0, pc, a) for y0 in (False, True) for pc in (0, N_PC) for a in ALPHAS]
    scores_v1 = {o: {c: [] for c in cfg_v1} for o in obs}
    cfg_v0 = [(var, a) for var in ("lin", "int") for a in V0_ALPHAS]
    scores_v0 = {o: {c: [] for c in cfg_v0} for o in obs}
    pers = {o: [] for o in obs}
    for kind, key, train, test, cut in F:
        # ---- v1 design (clip ranges from the training runs)
        raws = [design_v1(model, r)[1] for r in train]
        clip = (np.min(np.vstack(raws), axis=0), np.max(np.vstack(raws), axis=0))
        Xtr = np.vstack([design_v1(model, r, clip=clip)[0] for r in train])
        Xte = design_v1(model, test, clip=clip)[0]
        no_y0, all_cols = block_index(model, Xtr.shape[1])
        # ---- v0 design
        lam_tr = [RT.corridor_coordinate(r["actions"], meta["controls"], meta["r"], meta["p"]) for r in train]
        raw0 = np.vstack([RT.features(l, PERIOD.get(system))[1] for l in lam_tr])
        clip0 = (raw0.min(axis=0), raw0.max(axis=0))
        X0tr = np.vstack([RT.features(l, PERIOD.get(system), clip0)[0] for l in lam_tr])
        X0te = RT.features(RT.corridor_coordinate(test["actions"], meta["controls"], meta["r"], meta["p"]),
                           PERIOD.get(system), clip0)[0]
        n_lin0 = len(RT.FILTER_TAUS) + len(RT.RESET_TAUS) + (4 if PERIOD.get(system) else 0)
        sl = slice(cut, None)
        for o in obs:
            ytr = np.concatenate([r["y"][o] for r in train])
            yte = test["y"][o]
            for (y0, pc, a) in cfg_v1:
                cols = all_cols if y0 else no_y0
                f = ridge(Xtr[:, cols], ytr, a, pc)
                scores_v1[o][(y0, pc, a)].append(s_score(ridge_apply(f, Xte[:, cols])[sl], yte[sl], sigma[o]))
            for (var, a) in cfg_v0:
                cols = list(range(n_lin0)) if var == "lin" else list(range(X0tr.shape[1]))
                f = ridge(X0tr[:, cols], ytr, a)
                scores_v0[o][(var, a)].append(s_score(ridge_apply(f, X0te[:, cols])[sl], yte[sl], sigma[o]))
            pers[o].append(s_score(np.full(len(yte), float(test["initial"][o]))[sl], yte[sl], sigma[o]))
    best_v1 = {o: max(cfg_v1, key=lambda c: np.mean(scores_v1[o][c])) for o in obs}
    best_v0 = {o: max(cfg_v0, key=lambda c: np.mean(scores_v0[o][c])) for o in obs}
    fold_v1 = np.mean([scores_v1[o][best_v1[o]] for o in obs], axis=0)
    fold_v0 = np.mean([scores_v0[o][best_v0[o]] for o in obs], axis=0)
    fold_p = np.mean([pers[o] for o in obs], axis=0)
    gain = fold_v1 - fold_v0
    rng = np.random.default_rng(0)
    boot = [rng.choice(gain, len(gain)).mean() for _ in range(2000)]
    kinds = [f[0] for f in F]
    fc = [i for i, k in enumerate(kinds) if k == "fc"]
    lo = [i for i, k in enumerate(kinds) if k == "loro"]
    summary = {
        "v1": round(float(fold_v1.mean()), 4), "v0": round(float(fold_v0.mean()), 4), "persistence": round(float(fold_p.mean()), 4),
        "v1_fc": round(float(fold_v1[fc].mean()), 4), "v0_fc": round(float(fold_v0[fc].mean()), 4), "pers_fc": round(float(fold_p[fc].mean()), 4),
        "v1_loro": round(float(fold_v1[lo].mean()), 4), "v0_loro": round(float(fold_v0[lo].mean()), 4), "pers_loro": round(float(fold_p[lo].mean()), 4),
        "gain_v1_minus_v0": round(float(gain.mean()), 4), "p_gain_pos": round(float(np.mean(np.array(boot) > 0)), 3),
        "promote_v1": bool(gain.mean() >= 0.01 and np.mean(np.array(boot) > 0) >= 0.8),
        "beats_persistence": bool(fold_v1.mean() > fold_p.mean()),
        "config": {o: {"y0": best_v1[o][0], "pcq": best_v1[o][1], "alpha": best_v1[o][2]} for o in obs},
        "per_obs_v1": {o: round(float(np.mean(scores_v1[o][best_v1[o]])), 4) for o in obs},
        "folds": [f"{k}:{key}" for k, key, *_ in F],
    }
    return runs, model, best_v1, best_v0, sigma, summary


def final_fit(system, meta, runs, model, best, sigma):
    raws = [design_v1(model, r)[1] for r in runs]
    clip = (np.min(np.vstack(raws), axis=0), np.max(np.vstack(raws), axis=0))
    model = dict(model, clip_min=clip[0].tolist(), clip_max=clip[1].tolist(), version="l2v1", system=system, obs={})
    X = np.vstack([design_v1(model, r, clip=clip)[0] for r in runs])
    no_y0, all_cols = block_index(model, X.shape[1])
    for o in meta["observables"]:
        y0, pc, a = best[o]
        cols = all_cols if y0 else no_y0
        y = np.concatenate([r["y"][o] for r in runs])
        f = ridge(X[:, cols], y, a, pc)
        rngv = float(y.max() - y.min())
        lo = max(0.0, float(y.min()) - 0.5 * rngv)
        hi = float(y.max()) + 0.5 * rngv
        if o in RATIO_OBS:
            hi = min(hi, 1.0)
        kept = [c for c, k in zip(cols, f["keep"]) if k]
        model["obs"][o] = {"cols": kept, "mu": f["mu"].tolist(), "sd": f["sd"].tolist(), "beta": f["beta"].tolist(),
                           "intercept": f["intercept"], "lo": lo, "hi": hi,
                           "pca": None if f["pca"] is None else f["pca"].tolist(),
                           "q_mu": None if f["pca"] is None else f["q_mu"].tolist(),
                           "q_sd": None if f["pca"] is None else f["q_sd"].tolist(),
                           "y0": y0, "alpha": a, "sigma": sigma[o]}
    return model


def final_fit_v0(system, meta, runs, best, sigma):
    """v0 corridor architecture refitted on ALL runs (used where the per-control model does not win CV)."""
    period = PERIOD.get(system)
    lams = [RT.corridor_coordinate(r["actions"], meta["controls"], meta["r"], meta["p"]) for r in runs]
    raw = np.vstack([RT.features(l, period)[1] for l in lams])
    clip = (raw.min(axis=0), raw.max(axis=0))
    X = np.vstack([RT.features(l, period, clip)[0] for l in lams])
    n_lin0 = len(RT.FILTER_TAUS) + len(RT.RESET_TAUS) + (4 if period else 0)
    model = {"system": system, "version": "l2v1", "arch": "corridor", "controls": meta["controls"], "r": meta["r"],
             "p": meta["p"], "period": period, "filt_min": clip[0].tolist(), "filt_max": clip[1].tolist(), "obs": {}}
    for o in meta["observables"]:
        var, a = best[o]
        cols = list(range(n_lin0)) if var == "lin" else list(range(X.shape[1]))
        y = np.concatenate([r["y"][o] for r in runs])
        f = ridge(X[:, cols], y, a)
        rngv = float(y.max() - y.min())
        lo = max(0.0, float(y.min()) - 0.5 * rngv)
        hi = float(y.max()) + 0.5 * rngv
        if o in RATIO_OBS:
            hi = min(hi, 1.0)
        kept = [c for c, k in zip(cols, f["keep"]) if k]
        model["obs"][o] = {"cols": kept, "mu": f["mu"].tolist(), "sd": f["sd"].tolist(), "beta": f["beta"].tolist(),
                           "intercept": f["intercept"], "lo": lo, "hi": hi, "pca": None, "variant": var, "alpha": a,
                           "sigma": sigma[o]}
    return model


def main():
    meta = load()
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    allsum = {}
    for s in SYSTEMS:
        runs, model, best, best0, sigma, summary = evaluate_system(s, meta[s], census)
        if summary["promote_v1"]:
            final = final_fit(s, meta[s], runs, model, best, sigma)
            summary["exported_arch"] = "per_control"
        else:
            final = final_fit_v0(s, meta[s], runs, best0, sigma)
            summary["exported_arch"] = "corridor (v0 architecture refit on all runs; per-control lost CV)"
        d = ROOT / "models" / s / "l2v1"
        d.mkdir(parents=True, exist_ok=True)
        (d / "model.json").write_text(json.dumps(final))
        shutil.copy(ROOT / "runtime" / "l2_predict.py", d / "predict.py")
        (d / "metrics.json").write_text(json.dumps(summary, indent=1))
        rd = ROOT / "models" / "release" / "l2v1" / s
        if rd.exists():
            ledger.guard_release_dir(rd)
            shutil.rmtree(rd)
        shutil.copytree(d, rd, ignore=shutil.ignore_patterns("metrics.json"))
        allsum[s] = summary
        print(f"{s:17s} CV all={summary['v1']:.3f} (v0 {summary['v0']:.3f}, pers {summary['persistence']:.3f}) | "
              f"FC {summary['v1_fc']:.3f}/{summary['v0_fc']:.3f}/{summary['pers_fc']:.3f} | "
              f"LORO {summary['v1_loro']:.3f}/{summary['v0_loro']:.3f}/{summary['pers_loro']:.3f} | "
              f"gain {summary['gain_v1_minus_v0']:+.3f} P>0 {summary['p_gain_pos']:.2f} promote={summary['promote_v1']} | "
              f"y0 used: {[o for o, c in summary['config'].items() if c['y0']]} | exported: {summary['exported_arch'][:11]}")
    (ROOT / "models" / "l2v1_summary.json").write_text(json.dumps(allsum, indent=1))


if __name__ == "__main__":
    main()
