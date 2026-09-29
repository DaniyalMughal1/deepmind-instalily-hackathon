"""Public-like 4,000-step schedule generators (schedule-inference lane, PUBLIC_TOP5_PUSH).

Library:
  public_like(meta, n, rng, kind=None) -> list of n action dicts (piecewise constant, inside the published bounds).
      kind in {"sustained", "order", "recovery", "composition"} or None (category drawn uniformly, as the 4 public
      categories are equally weighted).  This is the family inferred from the ~60 exact public deltas; see
      evidence: public_top5/analysis/schedules/infer_family.py, bite_all_rows.json, bite_key_rows.json.
  tagged(meta, n, rng, weights) -> (actions, tags): hold-type mixture used by the inference (every step tagged).
  FAMILIES: name -> gen(meta, n, rng) for every candidate family that was tested.
  regimes(system, actions) -> per-step regime labels used by the CLI and the per-system lanes.

CLI (per-system regime frequencies under a family, default the inferred one):
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/tools/pubsched.py [--family public_like] [--episodes 40]
      [--system supply_chain] [--seed 7]

Hold types (the building blocks; r = reference recovery action, p = reference pulse action):
  R    all controls at r
  P    all controls pulsed: r + lam_c (p - r), lam_c ~ U(0.7, 1) independently per control (kit brief wording)
  P1   all controls exactly at p
  PH   all controls pulsed with lam_c ~ U(0.85, 1)
  PSUB a random non-empty proper subset of controls pulsed (lam_c ~ U(0.7, 1)), the rest at r
  SP   one control pulsed (lam ~ U(0.7, 1)), the rest at r
  SU   one control at an independent uniform level inside its bounds, the rest at r
  CU   one control moves to a uniform level, the others KEEP their previous values (sequential composition)
  JU   every control at an independent uniform level (the _runner 30% branch)
  JL   every control at r + lam (p - r) with ONE shared lam ~ U(0, 1)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HOLD_TYPES = ["R", "P", "P1", "PH", "PSUB", "SP", "SU", "CU", "JU", "JL", "X4", "XLH", "XS"]


def _clip(meta, a):
    return {c: float(min(hi, max(lo, a[c]))) for c, (lo, hi) in meta["bounds"].items()}


def _r(meta):
    return {c: float(meta["r"][c]) for c in meta["bounds"]}


def _toward(meta, lam):
    lam = lam if isinstance(lam, dict) else {c: lam for c in meta["bounds"]}
    return _clip(meta, {c: meta["r"][c] + lam[c] * (meta["p"][c] - meta["r"][c]) for c in meta["bounds"]})


def _loguni(rng, lo, hi):
    return int(np.exp(rng.uniform(np.log(lo), np.log(hi))))


def hold_action(meta, typ, rng, prev=None):
    """One hold's action for hold type `typ` (see module doc)."""
    ctrls = list(meta["bounds"])
    r = _r(meta)
    if typ == "R":
        return r
    if typ == "P":
        return _toward(meta, {c: float(rng.uniform(0.7, 1.0)) for c in ctrls})
    if typ == "P1":
        return _toward(meta, 1.0)
    if typ == "PH":
        return _toward(meta, {c: float(rng.uniform(0.85, 1.0)) for c in ctrls})
    if typ == "PSUB":
        k = int(rng.integers(1, len(ctrls))) if len(ctrls) > 1 else 1
        sub = set(rng.choice(ctrls, size=k, replace=False).tolist())
        return _toward(meta, {c: (float(rng.uniform(0.7, 1.0)) if c in sub else 0.0) for c in ctrls})
    if typ == "SP":
        c0 = ctrls[int(rng.integers(len(ctrls)))]
        return _toward(meta, {c: (float(rng.uniform(0.7, 1.0)) if c == c0 else 0.0) for c in ctrls})
    if typ == "SU":
        c0 = ctrls[int(rng.integers(len(ctrls)))]
        a = dict(r)
        a[c0] = float(rng.uniform(*meta["bounds"][c0]))
        return a
    if typ == "CU":
        c0 = ctrls[int(rng.integers(len(ctrls)))]
        a = dict(prev if prev is not None else r)
        a[c0] = float(rng.uniform(*meta["bounds"][c0]))
        return _clip(meta, a)
    if typ == "JU":
        return {c: float(rng.uniform(*meta["bounds"][c])) for c in ctrls}
    if typ == "JL":
        return _toward(meta, float(rng.uniform(0.0, 1.0)))
    if typ == "X4":   # every control independently at its lower bound, upper bound, r, or a pulse level
        a = {}
        for c, (lo, hi) in meta["bounds"].items():
            k = int(rng.integers(4))
            a[c] = [lo, hi, r[c], r[c] + float(rng.uniform(0.7, 1.0)) * (meta["p"][c] - r[c])][k]
        return _clip(meta, a)
    if typ == "XLH":  # every control independently at its lower or upper bound
        return {c: float(meta["bounds"][c][int(rng.integers(2))]) for c in ctrls}
    if typ == "XS":   # one control at its lower or upper bound, the rest at r
        c0 = ctrls[int(rng.integers(len(ctrls)))]
        a = dict(r)
        a[c0] = float(meta["bounds"][c0][int(rng.integers(2))])
        return a
    raise ValueError(typ)


def tagged(meta, n, rng, weights=None, hold=(5, 400), recover=0.5):
    """Hold-type mixture: each non-R hold is followed by an R recovery hold with probability `recover`."""
    weights = weights or {t: 1.0 for t in HOLD_TYPES if t != "R"}
    types = list(weights)
    w = np.array([weights[t] for t in types], float)
    w = w / w.sum()
    acts, tags, prev = [], [], _r(meta)
    while len(acts) < n:
        typ = types[int(rng.choice(len(types), p=w))]
        a = hold_action(meta, typ, rng, prev)
        L = _loguni(rng, *hold)
        acts += [a] * L
        tags += [typ] * L
        prev = a
        if typ != "R" and rng.random() < recover:
            L = _loguni(rng, 20, 600)
            acts += [_r(meta)] * L
            tags += ["R"] * L
            if typ != "CU":
                prev = _r(meta)
    return acts[:n], tags[:n]


# ----------------------------------------------------------------------------------------------- candidate families
def fam_runner(meta, n, rng):
    """build/_runner.schedule verbatim (35% r, 35% joint pulse lam U(.7,1) per control, 30% JU; holds 5-400)."""
    bounds, r, p = meta["bounds"], meta["r"], meta["p"]
    out, t = [], 0
    while t < n:
        hold = int(np.exp(rng.uniform(np.log(5), np.log(400))))
        kind = rng.random()
        action = {}
        for c, (lo, hi) in bounds.items():
            if kind < 0.35:
                v = r[c]
            elif kind < 0.7:
                v = r[c] + rng.uniform(0.7, 1.0) * (p[c] - r[c])
            else:
                v = rng.uniform(lo, hi)
            action[c] = float(min(hi, max(lo, v)))
        out.extend([action] * min(hold, n - t))
        t += hold
    return out


def fam_mimic(meta, n, rng):
    """src/schedules.category_mimic, category drawn per episode."""
    sys.path.insert(0, str(ROOT / "src"))
    from schedules import category_mimic
    kind = ["sustained", "order", "recovery", "composition"][int(rng.integers(4))]
    return category_mimic(meta, kind, n, rng)


def _mix(weights, recover=0.5):
    return lambda meta, n, rng: tagged(meta, n, rng, weights, recover=recover)[0]


FAMILIES = {
    "runner": fam_runner,
    "mimic": fam_mimic,
    "rp_binary": _mix({"P": 1, "PSUB": 2, "R": 1}),
    "joint_lamU": _mix({"JL": 1}, recover=1.0),
    "sep_joint": _mix({"SU": 1, "P": 1}),
    "sep_joint_hi": _mix({"SU": 1, "PH": 1}),
    "sep_seq_joint": _mix({"SU": 1, "CU": 1, "P": 1}),
    "all_types": _mix({t: 1.0 for t in HOLD_TYPES if t != "R"}),
    "extreme_mix": _mix({"PH": 1, "P1": 1, "SU": 1, "SP": 1, "X4": 2}),
    "runner_long": lambda meta, n, rng: tagged(meta, n, rng, {"P": 1, "JU": 0.86}, hold=(100, 2000), recover=1.0)[0],
}


# ------------------------------------------------------------------------------------------------ inferred family
def public_like(meta, n, rng, kind=None):
    """Inferred public-like family (evidence: public_top5/analysis/schedules/infer_family.py).  Category-structured mixture:
      sustained   long holds (600-2000) of r / kit pulse P / independent interior JU / single-control SU
      order       3 blocks drawn from {P, JU, SU, SP} replayed in random permutations, r gaps between replays
      recovery    kit-literal stress pulses (lam_c ~ U(0.7, 1) per control, 10-200 steps) separated by r gaps 20-800
      composition sequential composition: from r, one control at a time moves to a uniform level and the others KEEP
                  their values (CU chains, 'separately'), or several controls jump toward p together ('jointly')
    What the public deltas identify: interior multi-control states (JU/CU) must exist (hospital dg<0.4 under load,
    power-grid dispatch in (0.5, 150) with low interconnector, traffic partial states), single-control moves exist,
    full pulses exist.  NOT identified: hold lengths, category internals, lambda law.  Known conflict: the exact
    supply_chain R6 zero wants no order>=35 & 0.6<=receiving<1.2 rows, which this family (and the kit brief's
    70-100% pulses) still produce; treat that band as unverified exposure."""
    kind = kind or ["sustained", "order", "recovery", "composition"][int(rng.integers(4))]
    r = _r(meta)
    ctrls = list(meta["bounds"])
    out = []
    if kind == "sustained":
        while len(out) < n:
            typ = ["R", "P", "JU", "SU"][int(rng.integers(4))]
            out += [hold_action(meta, typ, rng)] * int(rng.integers(600, 2000))
    elif kind == "order":
        blocks = [(hold_action(meta, ["P", "JU", "SU", "SP"][int(rng.integers(4))], rng), _loguni(rng, 50, 500))
                  for _ in range(3)]
        while len(out) < n:
            for i in rng.permutation(len(blocks)):
                out += [blocks[i][0]] * blocks[i][1]
            out += [r] * _loguni(rng, 50, 400)
    elif kind == "recovery":
        while len(out) < n:
            out += [hold_action(meta, "P", rng)] * _loguni(rng, 10, 200)
            out += [r] * _loguni(rng, 20, 800)
    else:
        cur = dict(r)
        while len(out) < n:
            if rng.random() < 0.7:
                cur = hold_action(meta, "CU", rng, cur)
            else:
                k = int(rng.integers(2, len(ctrls) + 1)) if len(ctrls) > 1 else 1
                sub = set(rng.choice(ctrls, size=k, replace=False).tolist())
                cur = _toward(meta, {c: (float(rng.uniform(0.7, 1.0)) if c in sub else 0.0) for c in ctrls})
            out += [cur] * _loguni(rng, 50, 500)
            if rng.random() < 0.25:
                cur = dict(r)
                out += [cur] * _loguni(rng, 20, 400)
    return [_clip(meta, a) for a in out[:n]]


FAMILIES["public_like"] = public_like


# ------------------------------------------------------------------------------------------------ regime labels
def regimes(system, meta, actions):
    """Coarse per-step regime labels: 'r', 'p-ish' (every moved control >= 70% toward p), 'single' (one control off r),
    'multi-interior' (>= 2 controls off r and not p-ish), plus system flags used in the public-delta analysis."""
    r, p = meta["r"], meta["p"]
    labs, flags = [], {}
    fl = {"sc_mid_band(order>=35&0.6<=recv<1.2)": lambda a: a["order_quantity"] >= 35 and 0.6 <= a["receiving_effort"] < 1.2,
          "hq_dg<0.4": lambda a: a["diagnostic_allocation"] < 0.4,
          "ad_bid[0.75,1.25]": lambda a: 0.75 <= a["bid"] <= 1.25,
          "soc_bridge>0.8": lambda a: a["bridge_outreach"] > 0.8,
          "pg_dispatch>=0.5": lambda a: a["reserve_dispatch"] >= 0.5,
          "mkt_interest_only": lambda a: a["interest_rate"] > 0 and a["transaction_tax"] == 0,
          "wl_quota>=5": lambda a: a["hunting_quota"] >= 5}
    sysfl = {k: f for k, f in fl.items() if all(c in meta["bounds"] for c in _ctrl_names(k))}
    cnt = {k: 0 for k in sysfl}
    for a in actions:
        off = [c for c in meta["bounds"] if abs(a[c] - r[c]) > 1e-9]
        if not off:
            labs.append("r")
        else:
            fr = [(a[c] - r[c]) / (p[c] - r[c]) if p[c] != r[c] else 0.0 for c in off]
            if all(0.7 - 1e-9 <= f <= 1 + 1e-9 for f in fr):
                labs.append("p-ish" if len(off) > 1 else "single")
            elif len(off) == 1:
                labs.append("single")
            else:
                labs.append("multi-interior")
        for k, f in sysfl.items():
            cnt[k] += bool(f(a))
    for k in cnt:
        flags[k] = cnt[k] / max(1, len(actions))
    return labs, flags


def _ctrl_names(flag):
    return {"sc": ["order_quantity", "receiving_effort"], "hq": ["diagnostic_allocation"], "ad": ["bid"],
            "soc": ["bridge_outreach"], "pg": ["reserve_dispatch"], "mkt": ["interest_rate", "transaction_tax"],
            "wl": ["hunting_quota"]}[flag.split("_")[0]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", default="public_like", choices=sorted(FAMILIES))
    ap.add_argument("--episodes", type=int, default=40)
    ap.add_argument("--system", default=None)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    meta_all = json.loads((ROOT / "static" / "kit_meta.json").read_text())
    systems = [a.system] if a.system else list(meta_all)
    gen = FAMILIES[a.family]
    for s in systems:
        meta = meta_all[s]
        rng = np.random.default_rng(a.seed)
        from collections import Counter
        lc, fsum = Counter(), Counter()
        for _ in range(a.episodes):
            acts = gen(meta, 4000, rng)
            labs, flags = regimes(s, meta, acts)
            lc.update(labs)
            for k, v in flags.items():
                fsum[k] += v / a.episodes
        tot = sum(lc.values())
        reg = " ".join(f"{k}={lc[k] / tot:.3f}" for k in ["r", "p-ish", "single", "multi-interior"])
        fl = " ".join(f"{k}={v:.4f}" for k, v in fsum.items())
        per_c = []
        for c in meta["bounds"]:
            vals = np.array([x[c] for x in gen(meta, 4000, np.random.default_rng(a.seed + 1))])
            per_c.append(f"{c}:atr={np.mean(np.isclose(vals, meta['r'][c])):.2f}")
        print(f"{s:17s} {a.family}: {reg} | {fl}\n{'':17s} {' '.join(per_c)}")


if __name__ == "__main__":
    main()
