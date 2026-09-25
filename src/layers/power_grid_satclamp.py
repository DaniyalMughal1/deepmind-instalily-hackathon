# Production copy of Shadow structure/r3/power_grid/layer.py (sha256 e81fa85b698d167a), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""power_grid Round 3 structure add-on: renewable-share saturation clamp under heavy reserve dispatch.

Mechanism (verified on every real run that reaches it; see e01/e02 in this folder):
  Under heavy reserve dispatch, renewable delivery is curtailed at the connection and the renewable share of
  delivered generation sits on a plateau that depends only on the interconnector setting:
      renewable_share_t = a + b * interconnector_t          ((dispatch_t, interconnector_t) in the saturation domain)
  The plateau is reached in the same step as the dispatch onset (lag 0) and is flat within <= 0.04 sigma across
  dispatch 105-150, price 0-1.5, charging 0-1 and load 64-170 (14 plateaus in 4 runs). Outside the domain the layer
  does nothing: the best-public L1 output is returned unchanged.
  Saturation domain (evidence-bounded, fixed constants, nothing fitted):
      dispatch >= D_SAT                                      for interconnector <= IC_BOX
      dispatch >= D_SAT + (ic - IC_BOX) (D_MAX - D_SAT) / (1 - IC_BOX)   for interconnector > IC_BOX
  i.e. the kit's recovery-pulse box (70-100 % of the r -> p distance: dispatch >= 105, interconnector <= 0.44), where
  the E103L ladder verifies the plateau at (0.44, 105), (0.405, 110.7), (0.356, 111.2), (0.388, 148.1), plus the
  chord from the box corner (0.44, 105) to the verified bound corner (1.0, 150) (E102A/B, OAT, aprbs). The onset
  dispatch was never observed for interconnector > 0.44 below 150; any onset boundary that is linear in the
  interconnector and consistent with the two verified corners lies below this chord, so the layer never acts where
  the plateau is unverified under that assumption.

Pre-declared choices (fixed before any S1 score was computed, none searched on the gate fold):
  D_SAT = 105    the kit's recovery pulses use 70-100 % of the r -> p distance, i.e. dispatch in [105, 150]; the
                 lowest dispatch at which the real data show the plateau (E103L ladder, 105.0 / 110.7 / 111.2).
  IC_BOX = 0.44  the same 70 % point on the interconnector (1 - 0.7 * 0.8); D_MAX = 150 the dispatch bound.
  (a, b)         ordinary least squares of renewable_share on interconnector over ALL training rows with
                 dispatch >= D_SAT (no settling filter: the plateau is reached at lag 0); b = 0 and a = mean if the
                 training rows hold fewer than two interconnector levels.
  interconnector is clipped to the range seen on those training rows (the fitted line is never extrapolated);
  the plateau is clipped to [0, 1] (a ratio). Missing / NaN / out-of-bound actions are clipped to the control
  bounds or replaced by the reference action r.
  Disclosure: D_SAT, the fit form and the clip were fixed before the first screen; the IC_BOX/chord domain limit was
  added after it, from the no-ground-truth coverage analysis (d04/d05: on uniform-level schedules ~55 % of changed
  steps fell where the onset is unobserved). It changes no real-data step (every real saturated reading lies inside),
  so S1/S2/S3 are identical to the first screen (superseded/s01_judge_v1_domain_all.json); it only lowers risk.
Two-sided (equality) clamp, not a floor: it also stops the base drifting above the plateau (Round 1 verifier).
Post-hoc: the best-public L1 is refitted exactly as boot.best_known_recipe does per fold; the layer never feeds back.
Port (checked in t01_port_tests.py, parity 0.0 on every real run through runtime/l1st_predict.py): register
  runtime/l1st_predict.py   _LAYERS["power_grid_satclamp"] = apply   (+ _num/_control/in_domain/plateau; numpy+math)
  src/structure.py          LAYER_FIT["power_grid"] = fit            (LayerRecipe with the L1 base, as ad_auction)
Released model.json = best-public l1v0 model.json + {"structure": fit(sd, all runs), "base_version": "l1v0"}.
"""
import math

import numpy as np

KIND = "power_grid_satclamp"
OBS = ("renewable_share",)
BASE = "best_public_posthoc"
SYSTEM = "power_grid"
D_SAT = 105.0
IC_BOX = 0.44
D_MAX = 150.0
TOL = 1e-6                     # 0.7 * 150 / 1 - 0.7 * 0.8 in floating point may land a hair off 105 / 0.44
DISPATCH, IC, REN = "reserve_dispatch", "interconnector", "renewable_share"


def _num(v, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _control(st, actions, c):
    lo, hi = st["bounds"][c]
    ref = st["ref"][c]
    out = np.empty(len(actions), dtype=float)
    for i, a in enumerate(actions):
        v = a.get(c, ref) if isinstance(a, dict) else ref
        out[i] = min(max(_num(v, ref), lo), hi)
    return out


def _rows(run, mask):
    n = len(run["actions"])
    return np.ones(n, bool) if mask is None else np.asarray(mask, bool)[:n]


def fit(sd, train):
    """Plateau line on the training rows only. Deterministic, closed form."""
    meta = sd["meta"]
    st = {"kind": KIND, "d_sat": D_SAT, "ic_box": IC_BOX, "d_max": D_MAX, "domain": "box_chord",
          "bounds": {c: [float(x) for x in meta["bounds"][c]] for c in (DISPATCH, IC)},
          "ref": {c: float(meta["r"][c]) for c in (DISPATCH, IC)}}
    X, Y, yall = [], [], []
    for run, mask in train:
        rows = _rows(run, mask)
        d = _control(st, run["actions"], DISPATCH)
        ic = _control(st, run["actions"], IC)
        y = np.asarray(run["y"][REN], dtype=float)
        ok = rows & np.isfinite(y)
        yall.append(y[ok])
        sat = ok & (d >= D_SAT - TOL)
        X.append(ic[sat])
        Y.append(y[sat])
    X, Y, yall = np.concatenate(X), np.concatenate(Y), np.concatenate(yall)
    st["y_default"] = float(np.mean(yall)) if len(yall) else 0.3
    st["n_rows"] = int(len(Y))
    if len(Y) == 0:
        st["active"] = False
        return st
    if len(np.unique(np.round(X, 3))) >= 2:
        b, a = np.polyfit(X, Y, 1)
    else:
        a, b = float(np.mean(Y)), 0.0
    st.update(active=True, a=float(a), b=float(b), ic_lo=float(X.min()), ic_hi=float(X.max()),
              n_ic_levels=int(len(np.unique(np.round(X, 3)))))
    return st


def in_domain(st, d, ic):
    """Steps where the plateau is evidence-bounded (see module docstring). domain 'all' = dispatch >= d_sat only
    (kept for the sensitivity record; not the shipped setting)."""
    sat = d >= st["d_sat"] - TOL
    if st.get("domain", "box_chord") == "all":
        return sat
    ib, dm = st.get("ic_box", IC_BOX), st.get("d_max", D_MAX)
    chord = st["d_sat"] + np.maximum(ic - ib, 0.0) * (dm - st["d_sat"]) / (1.0 - ib)
    return sat & (d >= chord - TOL)


def plateau(st, ic):
    icc = np.clip(ic, st["ic_lo"], st["ic_hi"])
    return np.clip(st["a"] + st["b"] * icc, 0.0, 1.0)


def apply(st, actions, initial, out):
    """Copy of out with renewable_share replaced by the plateau on saturation-domain steps. Never raises."""
    new = dict(out)
    try:
        actions = list(actions) if actions is not None else []
        n = len(actions)
        base = np.asarray(out[REN], dtype=float).copy() if REN in out else np.full(n, st.get("y_default", 0.3))
        if len(base) != n:
            return new
        bad = ~np.isfinite(base)
        if bad.any():
            base[bad] = st.get("y_default", 0.3)
        if not st.get("active") or n == 0:
            new[REN] = base
            return new
        d = _control(st, actions, DISPATCH)
        ic = _control(st, actions, IC)
        sat = in_domain(st, d, ic)
        ren = np.where(sat, plateau(st, ic), base)
        if np.all(np.isfinite(ren)):
            new[REN] = ren
    except Exception:
        return dict(out)
    return new
