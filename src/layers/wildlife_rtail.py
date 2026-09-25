# Production copy of Shadow structure/r3/wildlife/layer.py (sha256 f92474ae6c197723), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""wildlife Round 3 structure candidate (port-ready): r-equilibrium prey identity on the current best-public l2v0.

KIND  wildlife_rtail
OBS   prey_north, prey_south  (replaced only on r-hold tails; every other step and both predators = l2v0, unchanged)
BASE  best_public_posthoc: the uploaded pilot-only l2v0 (FixedRecipe, never refitted), exactly as
      recipes.best_known_recipe("wildlife") returns it.

Verified identity (sys_wildlife memo 1.1; Round 1 verifier "verified within noise"): under the reference recovery
action r = (hunting_quota 0, habitat_protection 1, corridor_access 0) -- the corner of the control box -- prey settle to
a sharp, history-free equilibrium K (121.3 +- 0.3 / 97.0 +- 0.1) after very different histories (reset transient,
300-step interior hold, 60-step p pulse, recovery ladder); tail slopes <= 0.1/step. l2v0 misses it after long non-r
periods because its slow corridor filters (tau 100/300) carry memory into the r hold.

Layer: s_t = number of consecutive steps up to and including t whose (clipped) action equals r exactly (the episode
start counts). If s_t >= H: prey_i(t) = K_i. Otherwise the base output is kept.
Fit (training rows only, pre-declared rule, deterministic, no search on the gate fold):
  K_i = median of prey_i over training rows with s >= S_K = 100 (tails of long r holds);
  H   = 1 + the largest s among training rows (s >= 1) that lie outside TOL = 3% of K_i in either region
        (a hold that ends outside tolerance forces H above its length; holds shorter than H do not constrain it).
  If fewer than MIN_TAIL = 10 training rows have s >= S_K, the layer is disabled (H = 10**9: output = base).
On the Production folds: S1 fold K = 121.25 / 96.82, H = 62 (set by the P1 post-pulse overshoot, s = 61 at t = 320);
all runs K = 121.16 / 96.80, H = 62.
"""
import math

import numpy as np

KIND = "wildlife_rtail"
OBS = ("prey_north", "prey_south")
BASE = "best_public_posthoc"
CONTROLS = ("hunting_quota", "habitat_protection", "corridor_access")
TOL = 0.03
S_K = 100
MIN_TAIL = 10
H_DISABLED = 10 ** 9
EPS = 1e-9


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


def r_run_length(st, actions):
    """s_t: consecutive steps at exactly r up to and including t."""
    at_r = np.ones(len(actions), bool)
    for c, u in zip(CONTROLS, _controls(st, actions)):
        at_r &= np.abs(u - st["ref"][c]) <= EPS
    s = np.zeros(len(actions), int)
    run = 0
    for i, flag in enumerate(at_r):
        run = run + 1 if flag else 0
        s[i] = run
    return s


def apply(st, actions, initial, out):
    """Copy of out with prey replaced by K on r-hold tails (s_t >= H). Never raises; any failure or non-finite value
    returns the base output unchanged. Output is bounded (K is a training median of real prey)."""
    res = dict(out)
    try:
        n = len(actions)
        if n == 0 or int(st["H"]) >= H_DISABLED:
            return res
        K = [float(k) for k in st["K"]]
        if not all(math.isfinite(k) and k >= 0.0 for k in K):
            return res
        tail = r_run_length(st, actions) >= int(st["H"])
        if not tail.any():
            return res
        for i, o in enumerate(OBS):
            new = np.where(tail, K[i], np.asarray(out[o], float))
            if new.shape != (n,) or not np.all(np.isfinite(new)):
                return dict(out)
            res[o] = new
    except Exception:
        return dict(out)
    return res


def fit(sd, train):
    """train: list of (run, row_mask or None). Uses only the masked training rows. JSON-serialisable result."""
    st = {"kind": KIND, "bounds": {c: [float(x) for x in sd["meta"]["bounds"][c]] for c in CONTROLS},
          "ref": {c: float(sd["meta"]["r"][c]) for c in CONTROLS}, "tol": TOL, "s_k": S_K}
    S, Y = [], []
    for r, mask in train:
        n = len(r["actions"])
        rows = np.ones(n, bool) if mask is None else np.asarray(mask, bool)
        S.append(r_run_length(st, r["actions"])[rows])
        Y.append(np.column_stack([np.asarray(r["y"][o], float) for o in OBS])[rows])
    S = np.concatenate(S) if S else np.zeros(0, int)
    Y = np.vstack(Y) if Y else np.zeros((0, 2))
    tail = S >= S_K
    if int(tail.sum()) < MIN_TAIL:
        st.update({"K": [float("nan"), float("nan")], "H": H_DISABLED, "n_tail_rows": int(tail.sum())})
        return st
    K = np.median(Y[tail], axis=0)
    bad = np.any(np.abs(Y - K[None, :]) > TOL * K[None, :], axis=1) & (S > 0)
    H = int(S[bad].max()) + 1 if bad.any() else 1
    st.update({"K": [float(k) for k in K], "H": H, "n_tail_rows": int(tail.sum())})
    return st
