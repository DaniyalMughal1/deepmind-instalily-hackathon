# Production copy of Shadow structure/r5/wildlife/B/layer.py (sha256 e1e4c8f199dab580), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""wildlife Round 5 lane B candidate (port-ready): verified r-equilibrium restart of the incumbent's prey memory.

KIND  wildlife_restart
OBS   prey_north, prey_south  (replaced only on steps AFTER a verified r equilibrium and outside r-hold tails; every other
      step, and both predators always, are the incumbent chain's output, byte-identical)
BASE  best_public_chain: appended to the output of boot.best_known_recipe("wildlife") = st2 ChainRecipe
      (fixed pilot-only l2v0 root + wildlife_rtail), refitted per fold exactly as the incumbent is.

Verified law (real runs): under the exact reference recovery action r = (hunting_quota 0, habitat_protection 1,
corridor_access 0), the system relaxes to a unique, history-free equilibrium. wildlife_rtail already uses the state-level
form (prey = K on exact-r run lengths s >= H). This layer uses its dynamic consequence: once a verified equilibrium has
been reached, the future depends only on the actions taken after it. The incumbent's l2v0 root instead carries the old
history through the rest in its slow corridor filters (EMA tau 100/300 and their products), and that spurious memory
biases every excursion that follows the rest.

Layer (no new fitted parameter): s_t = exact-r run length (wildlife_rtail's definition; clipped controls, missing / NaN
-> r); H = wildlife_rtail's H fitted by wildlife_rtail's own rule on the same training rows (so it is always the
incumbent layer's H; disabled whenever rtail is disabled). tau(t) = latest step <= t with s >= H. For every step t with
tau(t) defined and s_t < H:
    prey_i(t) = l2v0 prey readout evaluated on the action history with actions[0..tau(t)] replaced by r
              = the same readout with every corridor-filter state set to l2v0's own r state (0) at each step with s >= H,
                filters clipped to l2v0's training range, reset-transient features on absolute t (unchanged), same
                filter products, same ridge readout and output clip.
Steps with s_t >= H keep the incumbent's value (rtail's K); steps before the first verified equilibrium keep the
incumbent's value; predators are never touched. On any failure, or any non-finite value, the incumbent output is
returned unchanged. The readout is a verbatim copy of the fixed best-public l2v0 root (pilot-only, never refitted).
"""
import json
import math

import numpy as np

KIND = "wildlife_restart"
OBS = ("prey_north", "prey_south")
BASE = "best_public_chain"
CONTROLS = ("hunting_quota", "habitat_protection", "corridor_access")
# l2v0 feature constants (runtime/l2st_predict.py; fit() asserts equality with the runtime module)
FILTER_TAUS = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0)
RESET_TAUS = (3.0, 10.0, 30.0, 100.0)
PAIRS = ((0, 0), (0, 3), (2, 2), (2, 4), (3, 3), (4, 4), (1, 5), (5, 5))
EPS = 1e-9                      # exact-r tolerance (wildlife_rtail.EPS)
H_DISABLED = 10 ** 9            # wildlife_rtail.H_DISABLED


def _num(v, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _controls(st, actions):
    """Per-control arrays, clipped to the bounds; missing / NaN / non-numeric values default to the reference r."""
    cols = []
    for c in CONTROLS:
        lo, hi = st["bounds"][c]
        ref = st["ref"][c]
        vals = []
        for a in actions:
            v = a.get(c, ref) if isinstance(a, dict) else ref
            vals.append(min(max(_num(v, ref), lo), hi))
        cols.append(np.array(vals, dtype=float))
    return cols


def _run_length(st, U):
    at_r = np.ones(len(U[0]), bool)
    for c, u in zip(CONTROLS, U):
        at_r &= np.abs(u - st["ref"][c]) <= EPS
    s = np.zeros(len(at_r), int)
    run = 0
    for i, flag in enumerate(at_r):
        run = run + 1 if flag else 0
        s[i] = run
    return s


def _lam(st, U):
    """l2v0 corridor coordinate: mean over moving controls of (u - r) / (p - r)."""
    lam = np.zeros(len(U[0]))
    k = 0
    for c, u in zip(CONTROLS, U):
        r, p = float(st["r"][c]), float(st["p"][c])
        if abs(p - r) > 1e-12:
            lam += (u - r) / (p - r)
            k += 1
    return lam / max(1, k)


def _restart_readout(st, lam, reset, first):
    """Prey readout rows first..n-1 with every filter state set to 0 wherever reset (the model's r state)."""
    n = len(lam)
    taus = [float(x) for x in st["filter_taus"]]
    a = [1.0 / x for x in taus]
    m = len(taus)
    F = np.zeros((n - first, m))
    state = [0.0] * m
    for i in range(first, n):
        if reset[i]:
            state = [0.0] * m
        else:
            li = float(lam[i])
            state = [a[j] * li + (1.0 - a[j]) * state[j] for j in range(m)]
        F[i - first] = state
    F = np.clip(F, np.array(st["filt_min"], float), np.array(st["filt_max"], float))
    t = np.arange(first + 1, n + 1, dtype=float)
    cols = [F, np.column_stack([np.exp(-t / float(x)) for x in st["reset_taus"]])]
    if st.get("period"):
        P = float(st["period"])
        cols.append(np.column_stack([f(2 * math.pi * k * t / P) for k in (1, 2) for f in (np.sin, np.cos)]))
    cols.append(np.column_stack([F[:, i] * F[:, j] for i, j in st["pairs"]]))
    X = np.column_stack(cols)
    res = {}
    for o in st["obs_restart"]:
        rd = st["readout"][o]
        Z = (X[:, rd["cols"]] - np.array(rd["mu"], float)) / np.array(rd["sd"], float)
        y = float(rd["intercept"]) + Z @ np.array(rd["beta"], float)
        res[o] = np.clip(y, float(rd["lo"]), float(rd["hi"]))
    return res


def apply(st, actions, initial, out):
    """Copy of out with prey replaced by the restarted l2v0 readout on post-equilibrium steps. Never raises; on any
    failure or non-finite value returns the incumbent output unchanged."""
    res = dict(out)
    try:
        n = len(actions)
        H = int(st["H"])
        if n == 0 or H >= H_DISABLED or H < 1:
            return res
        H_tail = int(st.get("H_tail", H))
        U = _controls(st, actions)
        s = _run_length(st, U)
        reset = s >= H
        # first verified equilibrium preceded by any non-r step (before it the restarted history equals the real one,
        # so earlier equilibria are exact no-ops and are skipped to keep those rows byte-identical)
        qual = reset & (np.cumsum(s == 0) > 0)
        if not qual.any():
            return res
        first = int(np.argmax(qual))
        idx = np.arange(n)
        change = (idx > first) & (s < H_tail)          # prey: r-hold tails keep rtail's K
        if not change.any():
            return res
        new = _restart_readout(st, _lam(st, U), reset, first)
        for o in st["obs_restart"]:
            base = np.asarray(out[o], float)
            if base.shape != (n,):
                return dict(out)
            y = np.concatenate([base[:first], new[o]])
            ch = change if o in OBS else (idx > first)  # sensitivity-only non-prey restart: no tail identity
            y = np.where(ch, y, base)
            if not np.all(np.isfinite(y)):
                return dict(out)
            res[o] = y
    except Exception:
        return dict(out)
    return res


def _root_model(root_model=None):
    """The fixed best-public l2v0 root (pilot-only corridor fit; identical in every fold)."""
    if root_model is None:
        from kitmeta import ROOT                        # Shadow and Production src/
        m = json.loads((ROOT / "models" / "release" / "best_public" / "wildlife" / "model.json").read_text())
    else:
        m = root_model
    rv = m.get("root_version", m.get("base_version", m.get("version")))
    assert rv == "l2v0", f"wildlife_restart needs the l2v0 root, got {rv!r}"
    return m


def _check_runtime_constants():
    try:
        import importlib.util
        from kitmeta import ROOT
        spec = importlib.util.spec_from_file_location("_l2st_rt", ROOT / "runtime" / "l2st_predict.py")
        rt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rt)
    except Exception:
        return
    assert tuple(rt.FILTER_TAUS) == FILTER_TAUS and tuple(rt.RESET_TAUS) == RESET_TAUS and tuple(rt.PAIRS) == PAIRS


def fit(sd, train, base_pred=None, root_model=None, obs=OBS):
    """train: list of (run, row_mask or None). H comes from wildlife_rtail's own rule on the same training rows; the
    readout is copied from the fixed l2v0 root. Deterministic, JSON-serialisable."""
    from layers import wildlife_rtail                   # src/layers (Shadow synced copy == Production)
    _check_runtime_constants()
    rt = wildlife_rtail.fit(sd, train)
    m = _root_model(root_model)
    st = {"kind": KIND,
          "bounds": {c: [float(x) for x in sd["meta"]["bounds"][c]] for c in CONTROLS},
          "ref": {c: float(sd["meta"]["r"][c]) for c in CONTROLS},
          "H": int(rt["H"]), "rtail_K": [float(k) for k in rt["K"]], "n_tail_rows": int(rt["n_tail_rows"]),
          "r": {c: float(m["r"][c]) for c in CONTROLS}, "p": {c: float(m["p"][c]) for c in CONTROLS},
          "filter_taus": list(FILTER_TAUS), "reset_taus": list(RESET_TAUS), "pairs": [list(p) for p in PAIRS],
          "filt_min": [float(x) for x in m["filt_min"]], "filt_max": [float(x) for x in m["filt_max"]],
          "period": m.get("period"), "obs_restart": list(obs),
          "readout": {o: {"cols": [int(c) for c in m["obs"][o]["cols"]],
                          "mu": [float(x) for x in m["obs"][o]["mu"]], "sd": [float(x) for x in m["obs"][o]["sd"]],
                          "beta": [float(x) for x in m["obs"][o]["beta"]], "intercept": float(m["obs"][o]["intercept"]),
                          "lo": float(m["obs"][o]["lo"]), "hi": float(m["obs"][o]["hi"])} for o in obs}}
    assert sorted(m["controls"]) == sorted(CONTROLS)
    return st
