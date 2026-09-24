"""Recalibrated promotion rule (plan §7 + §10.1; recalibrated 2026-09-24 after the L2 v1 public result).

  .venv/bin/python src/gate.py --retro      # replay the L2 v1 decision under this rule, against the public truth

Evidence (static/recalibration_v1.json, adversarial review): with one long run per system no local fold certifies a
public gain. In-run forward-chaining ranks candidates well but is biased upward; the out-of-run fold shrinks gains to
~0 and has little power. So local folds SCREEN, and the paired public A/B against the best-known score DECIDES:

  S1 out-of-run non-inferiority  HOL: hold out the whole long run, train candidate and best-known recipes on the short
                                 runs (a pilot-only best-known stays fixed), forecast the long run from reset, score
                                 t >= 120 only (the long run's first 120 actions replay the pilot, which is in training),
                                 each observed category (sustained / recovery / composition) weighted equally (kit: 1/4
                                 each; "order" has no long-run coverage). Gain >= -0.01.
  S2 in-run                      FC k = 400/700/1000: mean gain >= 0 against the deployed best-known (fixed, not refitted,
                                 when it is the pilot-only v0 -- this favours the candidate, so S2 is necessary only).
  S3 seed robustness             stochastic recipes must pass S1 on two disjoint seed sets.
  PUBLIC (decision)              upload for a paired public A/B; replace the best-known folder only if the public gain over
                                 the best-known score is >= T (plan §10.1); otherwise the best-known folder stays.
  FINAL                          build/make.py --phase final accepts only folders whose hash is the best-known hash.
Superiority statistics (gain, 50-step within-run bootstrap P) are reported for information only.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2v1 as V  # noqa: E402
from best_known import REPLACE_MARGIN  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from recipes import FixedRecipe, L2Recipe, PersistenceRecipe, exported_spec, step_scores, system_data  # noqa: E402

BLOCK = 50
NI_MARGIN = 0.01
T_PUBLIC = REPLACE_MARGIN      # single source: src/best_known.py
CATEGORY = {"twin_head": "sustained", "interior_hold": "sustained", "r_anchor": "sustained",
            "recovery_ladder": "recovery", "oat_block": "composition", "aprbs": "composition"}


def hol_weights(sd):
    """Per-step weights on the long run: 0 on the replayed pilot head, each category's steps summing to 1/3."""
    n = len(sd["long"]["actions"])
    head = next(b for name, a, b in sd["sections"] if name == "twin_head")
    cat = np.array([""] * n, dtype=object)
    for name, a, b in sd["sections"]:
        cat[a:b] = CATEGORY[name]
    w = np.zeros(n)
    live = np.arange(n) >= head
    cats = sorted({c for c in cat[live]})
    for c in cats:
        m = live & (cat == c)
        w[m] = 1.0 / (len(cats) * m.sum())
    return w, head


def hol_scores(sd, recipe):
    pred = recipe.fit(sd, [(r, None) for r in sd["short"]])(sd["long"])
    return step_scores(sd, pred, sd["long"])


def fc_scores(sd, recipe):
    L = sd["long"]
    t = np.arange(len(L["actions"]))
    out = []
    for k in V.FC_CUTS:
        pred = recipe.fit(sd, [(r, None) for r in sd["short"]] + [(L, t < k)])(L)
        out.append(float(step_scores(sd, pred, L)[k:].mean()))
    return np.array(out)


def block_bootstrap(d, w, seed=0, n=4000):
    """Within-run P(weighted mean gain > 0) over 50-step blocks. Not a probability of a public gain."""
    nb = int(np.ceil(len(d) / BLOCK))
    num = np.array([(d * w)[i * BLOCK:(i + 1) * BLOCK].sum() for i in range(nb)])
    den = np.array([w[i * BLOCK:(i + 1) * BLOCK].sum() for i in range(nb)])
    keep = den > 0
    num, den = num[keep], den[keep]
    idx = np.random.default_rng(seed).integers(0, len(num), size=(n, len(num)))
    return float(((num[idx].sum(axis=1) / den[idx].sum(axis=1)) > 0).mean())


def judge(sd, cand, inc, cand_alt=None):
    """Screen record for candidate vs incumbent on one system. cand_alt: same recipe with a disjoint seed set (S3)."""
    hi, fi = hol_scores(sd, inc), fc_scores(sd, inc)
    w, head = hol_weights(sd)
    ex = (np.arange(len(w)) >= sd["Hmax"]) & (w > 0)

    def s1(recipe):
        d = hol_scores(sd, recipe) - hi
        return float((d * w).sum()), float(d[ex].mean()), block_bootstrap(d, w), float(d[head:].mean())

    gain, extrap, p, gain_unweighted = s1(cand)
    fcg = float((fc_scores(sd, cand) - fi).mean())
    rec = {"gain_hol": gain, "gain_hol_unweighted": gain_unweighted, "gain_extrap": extrap, "p_within_run": p,
           "gain_fc": fcg, "hol_inc": float((hi * w).sum())}
    fails = []
    if gain < -NI_MARGIN:
        fails.append(f"S1 out-of-run {gain:+.3f} < -{NI_MARGIN}")
    if fcg < 0:
        fails.append(f"S2 in-run {fcg:+.3f} < 0")
    if cand_alt is not None:
        g2 = s1(cand_alt)[0]
        rec["gain_hol_alt_seeds"] = g2
        if g2 < -NI_MARGIN:
            fails.append(f"S3 alt seeds {g2:+.3f} < -{NI_MARGIN}")
    rec["screen_pass"], rec["fails"] = not fails, fails
    return rec


def incumbent_before(system, candidate_version):
    """Best public model scored before the candidate's first upload (what the candidate had to beat)."""
    reg = json.loads((ROOT / "models" / "best_known.json").read_text())[system]["history"]
    first = next(i for i, h in enumerate(reg) if h["version"] == candidate_version)
    prior = reg[:first]
    return max(prior, key=lambda h: h["score"]) if prior else None


def retro():
    """Replay the L2 v1 decision: which candidates pass the screen, and what the public A/B would then keep."""
    meta = load()
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    reg = json.loads((ROOT / "models" / "best_known.json").read_text())
    out, tot = {}, {"screen+public": 0.0, "promote_all": 0.0, "never": 0.0, "oracle": 0.0}
    print(f"{'system':17s} {'incumbent':15s} {'public':>8s} | {'S1 HOL':>7s} {'unw':>7s} {'extrap':>7s} {'P':>5s} {'S2 FC':>7s} | screen | kept after public A/B")
    for s in SYSTEMS:
        sd = system_data(s, meta[s], census)
        prior = incumbent_before(s, "l2v1") if any(h["version"] == "l2v1" for h in reg[s]["history"]) else None
        prior = prior or {"version": "l2v0", "score": None}
        inc = (FixedRecipe(json.loads((ROOT / "models" / s / "l2v0" / "model.json").read_text()), f"{s}:v0")
               if prior["version"] == "l2v0" else PersistenceRecipe())
        r = judge(sd, L2Recipe(exported_spec(s), "v1"), inc)
        v1 = next((h["score"] for h in reg[s]["history"] if h["version"] == "l2v1"), None)
        pub = None if v1 is None or prior["score"] is None else v1 - prior["score"]
        kept = bool(r["screen_pass"] and pub is not None and pub >= T_PUBLIC)
        if pub is not None:
            tot["screen+public"] += pub if kept else 0.0
            tot["promote_all"] += pub
            tot["oracle"] += max(pub, 0.0)
        r.update(incumbent=prior["version"], public=pub, kept=kept)
        out[s] = r
        pubs = f"{pub:+8.4f}" if pub is not None else "     n/a"
        print(f"{s:17s} {prior['version']:15s} {pubs} | {r['gain_hol']:+.3f} {r['gain_hol_unweighted']:+.3f} {r['gain_extrap']:+.3f} "
              f"{r['p_within_run']:5.2f} {r['gain_fc']:+.3f} | {'pass' if r['screen_pass'] else 'fail'}   | "
              f"{'v1 kept' if kept else ('reverted/none' if r['screen_pass'] else '-')}  {'; '.join(r['fails'])}")
    print("net public gain summed over systems (divide by 10 for the leaderboard mean): "
          + ", ".join(f"{k} {v:+.3f}" for k, v in tot.items()))
    (ROOT / "static" / "gate_retro_v1.json").write_text(json.dumps({"systems": out, "totals": tot}, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--retro", action="store_true")
    args = ap.parse_args()
    if args.retro:
        retro()
