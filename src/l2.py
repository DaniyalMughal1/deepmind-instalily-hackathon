"""Fit L2 (open-loop filter bank + ridge) per system and export a self-contained submission folder.

  .venv/bin/python src/l2.py fit [--version l2v0]    # -> models/<sys>/<version>/{predict.py, model.json, metrics.json}
                                                     #    models/release/<version>/<sys>/ (for build/make.py)
Validation (v0, one pilot run per system): forward-chaining inside the pilot. Train on steps [0, cut),
forecast the WHOLE run open-loop from reset, score only [cut, end). Cuts at the start of r2 and mid-pulse.
Score = mean 1/(1+|e|/sigma_proxy) against noisy readings, sigma_proxy = std of the observable over the pilot.
Per observable, choose (variant, ridge alpha) by that score, then refit on the full pilot.
"""
import argparse
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from pilot_report import load_pilot  # noqa: E402
from schedules import PILOT_SEGMENTS  # noqa: E402

_spec = importlib.util.spec_from_file_location("l2rt", ROOT / "runtime" / "l2_predict.py")
L2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(L2)

RATIO_OBS = {"renewable_share", "win_rate", "quality"}
ALPHAS = (0.3, 1.0, 3.0, 10.0, 30.0, 100.0, 300.0)
PERIODS = {"reservoir": 67.75}   # diagnosed in the pilot (sinusoid fit R^2 = 0.992); no other system shows a clock


def column_sets(n_filt, n_reset, n_per, n_pair):
    lin = list(range(n_filt + n_reset + n_per))
    return {"lin": lin, "int": lin + list(range(n_filt + n_reset + n_per, n_filt + n_reset + n_per + n_pair))}


def ridge_fit(X, y, alpha, pen):
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    keep = sd > 1e-9
    Z = (X[:, keep] - mu[keep]) / sd[keep]
    A = Z.T @ Z + alpha * np.diag(pen[keep])
    beta = np.linalg.solve(A, Z.T @ (y - y.mean()))
    return {"keep": keep, "mu": mu[keep], "sd": sd[keep], "beta": beta, "intercept": float(y.mean())}


def ridge_predict(fit, X):
    return fit["intercept"] + ((X[:, fit["keep"]] - fit["mu"]) / fit["sd"]) @ fit["beta"]


def score(pred, truth, sigma):
    return float(np.mean(1.0 / (1.0 + np.abs(pred - truth) / sigma)))


def fit_system(system, meta):
    head, oks = load_pilot(system)
    actions = head["actions"]
    obs = meta["observables"]
    Y = {o: np.array([float(r["observation"][o]) for r in oks]) for o in obs}
    n = len(actions)
    a, b, _ = PILOT_SEGMENTS[meta["prior_class"]]
    period = PERIODS.get(system)
    lam = L2.corridor_coordinate(actions, meta["controls"], meta["r"], meta["p"])
    X_full, filt_raw = L2.features(lam, period)
    n_filt, n_reset = len(L2.FILTER_TAUS), len(L2.RESET_TAUS)
    n_per = 4 if period else 0
    sets = column_sets(n_filt, n_reset, n_per, len(L2.PAIRS))
    pen = np.ones(X_full.shape[1])
    pen[sets["lin"][-1] + 1:] = 4.0          # interactions are penalised harder
    cuts = [a + b, a + b // 2]
    model = {"system": system, "version": None, "controls": meta["controls"], "r": meta["r"], "p": meta["p"],
             "period": period, "filt_min": filt_raw.min(axis=0).tolist(), "filt_max": filt_raw.max(axis=0).tolist(),
             "obs": {}}
    metrics = {}
    y0 = head["initial"]
    for o in obs:
        y = Y[o]
        sigma = float(np.std(y)) or 1.0
        best = None
        for variant, cols in sets.items():
            for alpha in ALPHAS:
                s = []
                for cut in cuts:
                    Xc, _ = L2.features(lam[:cut], period)
                    clip = (filt_raw[:cut].min(axis=0), filt_raw[:cut].max(axis=0))
                    Xall, _ = L2.features(lam, period, clip)
                    f = ridge_fit(Xc[:, cols], y[:cut], alpha, pen[cols])
                    s.append(score(ridge_predict(f, Xall[:, cols])[cut:], y[cut:], sigma))
                cand = (float(np.mean(s)), variant == "lin", alpha, variant, s)
                if best is None or cand[:3] > best[:3]:
                    best = cand
        cv, _, alpha, variant, per_cut = best
        pers = [score(np.full(n - c, float(y0[o])), y[c:], sigma) for c in cuts]
        cols = sets[variant]
        f = ridge_fit(X_full[:, cols], y, alpha, pen[cols])
        insample = score(ridge_predict(f, X_full[:, cols]), y, sigma)
        rng = float(y.max() - y.min())
        lo = max(0.0, float(y.min()) - 0.5 * rng)
        hi = float(y.max()) + 0.5 * rng
        if o in RATIO_OBS:
            hi = min(hi, 1.0)
        kept = [c for c, k in zip(cols, f["keep"]) if k]
        model["obs"][o] = {"cols": kept, "mu": f["mu"].tolist(), "sd": f["sd"].tolist(), "beta": f["beta"].tolist(),
                           "intercept": f["intercept"], "lo": lo, "hi": hi, "variant": variant, "alpha": alpha}
        metrics[o] = {"cv_l2": round(cv, 4), "cv_persistence": round(float(np.mean(pers)), 4),
                      "cv_per_cut": [round(v, 4) for v in per_cut], "insample_l2": round(insample, 4),
                      "variant": variant, "alpha": alpha, "sigma_proxy": sigma}
    return model, metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit"])
    ap.add_argument("--version", default="l2v0")
    args = ap.parse_args()
    meta = load()
    summary = {}
    release = ROOT / "models" / "release" / args.version
    for s in SYSTEMS:
        model, metrics = fit_system(s, meta[s])
        model["version"] = args.version
        d = ROOT / "models" / s / args.version
        d.mkdir(parents=True, exist_ok=True)
        (d / "model.json").write_text(json.dumps(model))
        shutil.copy(ROOT / "runtime" / "l2_predict.py", d / "predict.py")
        (d / "metrics.json").write_text(json.dumps(metrics, indent=2))
        rd = release / s
        if rd.exists():
            ledger.guard_release_dir(rd)
            shutil.rmtree(rd)
        shutil.copytree(d, rd, ignore=shutil.ignore_patterns("metrics.json"))
        cv = np.mean([m["cv_l2"] for m in metrics.values()])
        pe = np.mean([m["cv_persistence"] for m in metrics.values()])
        ins = np.mean([m["insample_l2"] for m in metrics.values()])
        summary[s] = {"cv_l2": round(float(cv), 4), "cv_persistence": round(float(pe), 4), "insample": round(float(ins), 4)}
        print(f"{s:17s} CV(held-out pilot tail) L2={cv:.3f} vs persistence={pe:.3f} | in-sample {ins:.3f} | "
              + " ".join(f"{o}:{m['variant']}/a{m['alpha']:g}" for o, m in metrics.items()))
    (ROOT / "models" / f"{args.version}_summary.json").write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
