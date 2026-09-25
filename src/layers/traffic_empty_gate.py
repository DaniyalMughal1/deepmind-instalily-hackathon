# Production copy of Shadow structure/r3/traffic/layer.py (sha256 bd53878fb5b7c123), verbatim except that the
# Shadow-only Candidate wrapper is removed; src/structure.py fits this layer and the runtime applies it.
"""Round 3 structure add-on for traffic: route-wise empty-network gate on the current best-public l2v0 (posthoc layer).

Mechanism (verified on the 6 real runs, 1,730 steps; evidence scripts e02-e06 and s01 in this folder):
  1. Admission identity. ramp_metering is the only admission gate: with ramp = 0 nothing enters, whatever the other
     controls are (E102A: toll 0 + ramp 0 for 30 steps -> flows 0; OAT single-control pulses at ramp 0 -> flows 0 and
     speeds within 0.2). The service controls do nothing on an empty network.
  2. Empty at reset. Every run starts with an empty network: flows are exactly 0 for >= 8 steps even under p (E101A/B)
     and 0 from step 1 in every run that starts at ramp 0 (P1, E102A, E102B, E103L). FAQ: the hidden reset state is a
     fixed convention. A network that has never admitted anything since reset reads the fresh free-flow speed once the
     y0 speed-reporting filter has settled (t >= 20): 48.61-49.21, mean 48.89, in P1 / E102A / E103L (all 3 fresh
     stretches, including E102A with toll 0).
  3. Route-wise drain with signal green share (discharge capacity ~ green share, standard signal physics). Route a is
     served by signal_timing, route b by 1 - signal_timing: E101A (signal 0.15) route a still jammed at +50 while route
     b cleared at +23; E101B (signal 0.85) route b drained at ~9.7/step until +48 while route a cleared at +36. At the
     reference share (r: signal 0.5) all 8 complete post-load drains end within 14-35 steps. The stock is
     buffer-bounded: at p ~48% of demand is rejected (P1 mass balance), exits run flat at ~21/step and speeds flatten
     after ~50 p steps, and a saturated stock (P1, 60 p steps) drains in 32/23 steps.
     => drain clock per route: C_i += min(1, g_i / g_i(r)) on every ramp == 0 step, reset to 0 on any admission step;
        route i is drained when ramp == 0 and C_i >= N_DRAIN.
  4. Empty-route outputs: flow_i = 0 exactly. Speed: fresh (never admitted) -> the fresh free-flow reading v_fresh_i
     (training median) for t >= T_REPORT; drained after a load -> the base speed clipped into the post-drain plateau
     band [lo_i, cap] (frozen learned journey time: 42.0-49.2 on every real step this rule gates).
  5. Everywhere: flows >= 0 and 0 <= speeds <= cap (empty-network ceiling 49.2; measurement noise SD 0.10).
Pre-declared constants (not searched on S1): N_DRAIN = 50 and Q_LO = 0.05 (Round 1 values), g_i(r) from the
reference action r, T_REPORT = 20 (memo 1.5: twin-vs-pilot speed gap ~0 after step 20). Fitted on training rows
only: cap, lo_i (post-drain rows), v_fresh_i (fresh rows). The base (fixed best-public l2v0) is never refitted.
"""
import math

import numpy as np

KIND = "traffic_empty_gate"
OBS = ("flow_a", "flow_b", "speed_a", "speed_b")
BASE = "best_public_posthoc"

N_DRAIN = 50.0          # drain-clock threshold in reference-share steps (Round 1 N; 8/8 r-drains end within 35)
Q_LO = 0.05             # lower edge of the post-drain speed band = 5% quantile of post-drain training speeds (Round 1)
T_REPORT = 20           # reset speed-reporting filter settles by step 20 (memo section 1.5)
EPS = 1e-9
ROUTES = (("flow_a", "speed_a", "a"), ("flow_b", "speed_b", "b"))
CONTROLS = ("ramp_metering", "signal_timing")


def _num(v, default):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    return x if math.isfinite(x) else default


def _control(st, actions, c):
    lo, hi = st["bounds"][c]
    ref = st["ref"][c]
    return np.array([min(max(_num(a.get(c) if isinstance(a, dict) else None, ref), lo), hi) for a in actions],
                    dtype=float)


def empty_masks(st, actions):
    """Per route: (fresh, drained) boolean masks. fresh = no admission since reset (ramp == 0 at every step so far);
    drained = ramp == 0 and the route's green-share drain clock since the last admission step >= N."""
    n = len(actions)
    ramp = _control(st, actions, "ramp_metering")
    sig = _control(st, actions, "signal_timing")
    closed = ramp <= EPS
    fresh = np.cumprod(closed).astype(bool) if n else np.zeros(0, bool)
    share = {"a": sig, "b": 1.0 - sig}
    out = {}
    for _, _, k in ROUTES:
        credit = np.minimum(1.0, np.maximum(share[k], 0.0) / max(float(st[f"g_ref_{k}"]), 1e-6))
        drained = np.zeros(n, bool)
        clock = 0.0
        for t in range(n):
            clock = clock + credit[t] if closed[t] else 0.0
            drained[t] = closed[t] and clock >= st["N"]
        out[k] = (fresh, drained & ~fresh)
    return out


def fit(sd, train):
    """Layer parameters from the training rows only. train: list of (run, mask or None); FC masks are prefixes."""
    meta = sd["meta"]
    st = {"kind": KIND, "N": N_DRAIN, "q_lo": Q_LO, "t_report": T_REPORT,
          "bounds": {c: [float(x) for x in meta["bounds"][c]] for c in CONTROLS},
          "ref": {c: float(meta["r"][c]) for c in CONTROLS},
          "g_ref_a": float(meta["r"]["signal_timing"]), "g_ref_b": 1.0 - float(meta["r"]["signal_timing"])}
    speeds, post, fr = [], {"a": [], "b": []}, {"a": [], "b": []}
    for run, m in train:
        n = len(run["actions"])
        rows = np.ones(n, bool) if m is None else np.asarray(m, bool)
        em = empty_masks(st, run["actions"])
        late = np.arange(n) >= T_REPORT
        for fo, so, k in ROUTES:
            y = np.asarray(run["y"][so], float)
            fresh, drained = em[k]
            speeds.append(y[rows])
            post[k].append(y[rows & drained & late])
            fr[k].append(y[rows & fresh & late])
    allsp = np.concatenate(speeds)
    st["cap"] = float(allsp.max()) if allsp.size else 49.2
    st["lo"], st["v_fresh"], st["n_post"], st["n_fresh"] = {}, {}, {}, {}
    for _, _, k in ROUTES:
        v = np.concatenate(post[k])
        st["lo"][k] = float(min(np.quantile(v, Q_LO), st["cap"])) if v.size else 0.0      # no evidence -> no lift
        st["n_post"][k] = int(v.size)
        f = np.concatenate(fr[k])
        st["v_fresh"][k] = float(min(np.median(f), st["cap"])) if f.size else None        # None -> band clip instead
        st["n_fresh"][k] = int(f.size)
    return st


def apply(st, actions, initial, out):
    """Copy of out with flow_a, flow_b, speed_a, speed_b replaced by the gated values. Never raises; finite outputs."""
    res = dict(out)
    try:
        n = len(actions)
        acts = [a if isinstance(a, dict) else {} for a in actions]
        em = empty_masks(st, acts)
        cap = float(st["cap"])
        late = np.arange(n) >= int(st.get("t_report", T_REPORT))
        new = {}
        for fo, so, k in ROUTES:
            fresh, drained = em[k]
            f = np.nan_to_num(np.asarray(out[fo], float), nan=0.0, posinf=0.0, neginf=0.0)
            s = np.nan_to_num(np.asarray(out[so], float), nan=cap, posinf=cap, neginf=0.0)
            f = np.where(fresh | drained, 0.0, np.maximum(f, 0.0))
            s = np.clip(s, 0.0, cap)
            vf = st["v_fresh"].get(k)
            if vf is not None:
                s = np.where(fresh & late, min(max(float(vf), 0.0), cap), s)
            else:
                drained = drained | fresh
            s = np.where(drained & late, np.clip(s, min(float(st["lo"][k]), cap), cap), s)
            new[fo], new[so] = f, s
        if all(len(v) == n and np.all(np.isfinite(v)) for v in new.values()):
            res.update(new)
    except Exception:
        return dict(out)
    return res
