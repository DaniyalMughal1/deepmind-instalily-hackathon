"""L2 forecaster (open-loop filter bank + ridge readout). Self-contained: numpy + scipy only.

Rung L2 of the approved ladder. v0 is fitted on the r->p->r pilot only, where every control moves
together, so the driving input is the scalar corridor coordinate
    lam(t) = mean over controls of (u_c - r_c) / (p_c - r_c)        (0 = recovery action r, 1 = pulse p)
Features: exponential filters of lam (state starts at r), reset-transient decays exp(-t/tau), optional
periodic terms (only where diagnosed), and a few filter products. Filter features are clipped to their
training range, so the output stays bounded for any schedule. Any failure falls back to persistence.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

try:
    from scipy.signal import lfilter
except Exception:  # scipy missing: pure-numpy loop below
    lfilter = None
try:
    from threadpoolctl import threadpool_limits
    _TPL = threadpool_limits(limits=1)
except Exception:
    _TPL = None

_T0 = time.monotonic()
_MODEL = None
FILTER_TAUS = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0)
RESET_TAUS = (3.0, 10.0, 30.0, 100.0)
PAIRS = ((0, 0), (0, 3), (2, 2), (2, 4), (3, 3), (4, 4), (1, 5), (5, 5))


def corridor_coordinate(actions, controls, r, p):
    lam = np.zeros(len(actions))
    moving = [c for c in controls if abs(p[c] - r[c]) > 1e-12]
    for c in moving:
        u = np.array([float(a.get(c, r[c])) if a.get(c) is not None else r[c] for a in actions])
        lam += (u - r[c]) / (p[c] - r[c])
    return lam / max(1, len(moving))


def ema(x, tau, x0=0.0):
    a = 1.0 / tau
    if lfilter is not None:
        y, _ = lfilter([a], [1.0, -(1.0 - a)], x, zi=[(1.0 - a) * x0])
        return y
    y, prev = np.empty(len(x)), x0
    for i, v in enumerate(x):
        prev = a * v + (1.0 - a) * prev
        y[i] = prev
    return y


def features(lam, period=None, filt_clip=None):
    """Design matrix (no intercept). Returns X and the raw (pre-clip) filter matrix."""
    n = len(lam)
    t = np.arange(1, n + 1, dtype=float)
    filt = np.column_stack([ema(lam, tau, 0.0) for tau in FILTER_TAUS])
    raw = filt.copy()
    if filt_clip is not None:
        filt = np.clip(filt, filt_clip[0], filt_clip[1])
    cols = [filt]
    cols.append(np.column_stack([np.exp(-t / tau) for tau in RESET_TAUS]))
    if period:
        cols.append(np.column_stack([f(2 * math.pi * k * t / period) for k in (1, 2) for f in (np.sin, np.cos)]))
    cols.append(np.column_stack([filt[:, i] * filt[:, j] for i, j in PAIRS]))
    return np.column_stack(cols), raw


# ---------------------------------------------------------------- v1: per-control filter bank (plan §6 L2)
V1_TAUS = (1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0)
V1_DTAUS = (10.0, 100.0)            # filtered |delta u| (switching / orientation)
V1_PAIR_TAUS = (10.0, 100.0)        # products of filtered controls (joint history, composition)
V1_Y0_TAUS = (3.0, 10.0, 30.0, 100.0, 300.0)


def features_v1(actions, initial, model, clip=True):
    """Returns the linear design matrix (no intercept) and the raw clip-able block for range bookkeeping."""
    controls = model["controls"]
    n = len(actions)
    t = np.arange(1, n + 1, dtype=float)
    lo, hi = np.array(model["u_lo"]), np.array(model["u_hi"])
    pre = np.array(model["prehistory"])
    U = np.empty((n, len(controls)))
    for j, c in enumerate(controls):
        U[:, j] = [float(a.get(c, model["r"][c])) if a.get(c) is not None else model["r"][c] for a in actions]
    U = np.clip((U - lo) / np.where(hi > lo, hi - lo, 1.0), -0.5, 1.5)
    filt = np.column_stack([ema(U[:, j], tau, pre[j]) for j in range(len(controls)) for tau in V1_TAUS])
    dU = np.abs(np.diff(np.vstack([pre, U]), axis=0))
    dfilt = np.column_stack([ema(dU[:, j], tau, 0.0) for j in range(len(controls)) for tau in V1_DTAUS])
    raw = np.hstack([filt, dfilt])
    if clip and "clip_min" in model:
        raw = np.clip(raw, np.array(model["clip_min"]), np.array(model["clip_max"]))
    filt, dfilt = raw[:, : filt.shape[1]], raw[:, filt.shape[1]:]
    k = len(V1_TAUS)
    pairs = []
    for tau in V1_PAIR_TAUS:
        ti = V1_TAUS.index(tau)
        cols = [filt[:, j * k + ti] for j in range(len(controls))]
        pairs += [cols[i] * cols[j] for i in range(len(cols)) for j in range(i + 1, len(cols))]
    blocks = [filt, dfilt]
    if pairs:
        blocks.append(np.column_stack(pairs))
    blocks.append(np.column_stack([np.exp(-t / tau) for tau in RESET_TAUS]))
    if model.get("y0_obs"):
        z = np.array([(float(initial.get(o, mu)) - mu) / sd for o, mu, sd in
                      zip(model["y0_obs"], model["y0_mu"], model["y0_sd"])])
        z = np.clip(np.nan_to_num(z), -4.0, 4.0)
        blocks.append(np.column_stack([np.full(n, zi) * np.exp(-t / tau) for zi in z for tau in V1_Y0_TAUS]
                                      + [np.full(n, zi) for zi in z]))
    if model.get("period"):
        P = model["period"]
        blocks.append(np.column_stack([f(2 * math.pi * kk * t / P) for kk in (1, 2) for f in (np.sin, np.cos)]))
    return np.hstack(blocks), raw


def readout(m, X):
    Z = (X[:, m["cols"]] - np.array(m["mu"])) / np.array(m["sd"])
    if m.get("pca") is not None:
        P = Z @ np.array(m["pca"])
        q = np.column_stack([P[:, i] * P[:, j] for i in range(P.shape[1]) for j in range(i, P.shape[1])])
        Z = np.hstack([Z, (q - np.array(m["q_mu"])) / np.array(m["q_sd"])])
    return m["intercept"] + Z @ np.array(m["beta"])


def forecast(model, actions, initial=None):
    if model.get("mode") == "per_control":
        X, _ = features_v1(actions, initial or {}, model)
    else:
        lam = corridor_coordinate(actions, model["controls"], model["r"], model["p"])
        X, _ = features(lam, model.get("period"), (np.array(model["filt_min"]), np.array(model["filt_max"])))
    out = {}
    for o, m in model["obs"].items():
        out[o] = np.clip(readout(m, X), m["lo"], m["hi"])
    return out


def _persistence(initial, n):
    row = {}
    for k, v in initial.items():
        try:
            x = float(v)
        except (TypeError, ValueError):
            x = 0.0
        row[k] = x if math.isfinite(x) else 0.0
    return [dict(row) for _ in range(n)]


def predict(initial, interventions, context):
    n = len(interventions)
    try:
        global _MODEL
        if _MODEL is None:
            _MODEL = json.loads(Path(__file__).with_name("model.json").read_text())
        model = _MODEL
        if set(model["obs"]) != set(initial) or time.monotonic() - _T0 > 1000:
            return _persistence(initial, n)
        with np.errstate(all="ignore"):
            pred = forecast(model, interventions, initial)
        names = list(initial)
        cols = [pred[k] for k in names]
        if any(len(c) != n or not np.all(np.isfinite(c)) for c in cols):
            return _persistence(initial, n)
        arr = np.column_stack(cols) if n else np.zeros((0, len(names)))
        return [dict(zip(names, map(float, row))) for row in arr]
    except Exception:
        return _persistence(initial, n)
