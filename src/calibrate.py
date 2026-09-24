"""Calibrate local validators against real public scores, then compare the new candidate with the actually
uploaded incumbent on identical out-of-sample segments (plan §7 / §10.1). Read-only analysis.

  .venv/bin/python src/calibrate.py --candidate l2v1 --incumbent-zip PUBLIC_0924_1020_a350f4cf.zip

Part 1 (calibration): for the incumbent vs persistence, which local signal predicts the PUBLIC gain?
  pilot-CV gain | saved-prediction long-run gain | saved-prediction all-arms gain  (sign agreement + Spearman)
Part 2 (candidate vs incumbent): folds = forward-chaining on the long run (k = 400/700/1000) + leave-one-run-out
  on short runs EXCEPT the pilot (the incumbent was trained on it). The candidate is refitted per fold with its
  exported configuration; the incumbent is the fixed uploaded model (persistence where none was uploaded).
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2v1 as V  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402

_spec = importlib.util.spec_from_file_location("l2rt", ROOT / "runtime" / "l2_predict.py")
RT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RT)


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def public_scores():
    led = [json.loads(l) for l in open(ROOT / "subs" / "ledger.jsonl")]
    out = {}
    for r in led:
        if r["event"] == "scored" and r["phase"] == "public":
            out.setdefault(r["zip"], {})[r["system"]] = r["score"]
    return out


def candidate_fold_scores(system, meta, census, cand_model):
    runs = V.load_runs(system)
    obs = meta["observables"]
    sigma = {o: cand_model["obs"][o]["sigma"] for o in obs}
    base = V.base_model(system, meta, census)
    per_control = cand_model.get("mode") == "per_control"
    res = []
    for kind, key, train, test, cut in V.folds(runs):
        if kind == "loro" and key == "P1":
            continue
        sl = slice(cut, None)
        if per_control:
            raws = [V.design_v1(base, r)[1] for r in train]
            clip = (np.min(np.vstack(raws), axis=0), np.max(np.vstack(raws), axis=0))
            Xtr = np.vstack([V.design_v1(base, r, clip=clip)[0] for r in train])
            Xte = V.design_v1(base, test, clip=clip)[0]
            no_y0, all_cols = V.block_index(base, Xtr.shape[1])
        else:
            per = V.PERIOD.get(system)
            lams = [RT.corridor_coordinate(r["actions"], meta["controls"], meta["r"], meta["p"]) for r in train]
            raw0 = np.vstack([RT.features(l, per)[1] for l in lams])
            clip0 = (raw0.min(axis=0), raw0.max(axis=0))
            Xtr = np.vstack([RT.features(l, per, clip0)[0] for l in lams])
            Xte = RT.features(RT.corridor_coordinate(test["actions"], meta["controls"], meta["r"], meta["p"]), per, clip0)[0]
            n_lin0 = len(RT.FILTER_TAUS) + len(RT.RESET_TAUS) + (4 if per else 0)
        sc = []
        for o in obs:
            m = cand_model["obs"][o]
            if per_control:
                cols = all_cols if m["y0"] else no_y0
                n_pc = V.N_PC if m["pca"] is not None else 0
            else:
                cols = list(range(n_lin0)) if m["variant"] == "lin" else list(range(Xtr.shape[1]))
                n_pc = 0
            ytr = np.concatenate([r["y"][o] for r in train])
            f = V.ridge(Xtr[:, cols], ytr, m["alpha"], n_pc)
            pred = np.clip(V.ridge_apply(f, Xte[:, cols]), m["lo"], m["hi"])
            sc.append(V.s_score(pred[sl], test["y"][o][sl], sigma[o]))
        res.append((kind, key, test, cut, float(np.mean(sc))))
    return res, sigma


def incumbent_score(inc_model, test, cut, sigma, obs):
    sl = slice(cut, None)
    if inc_model is None:     # persistence
        return float(np.mean([V.s_score(np.full(len(test["y"][o]), float(test["initial"][o]))[sl], test["y"][o][sl], sigma[o]) for o in obs]))
    pred = RT.forecast(inc_model, test["actions"], test["initial"])
    return float(np.mean([V.s_score(pred[o][sl], test["y"][o][sl], sigma[o]) for o in obs]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default="l2v1")
    ap.add_argument("--incumbent-zip", default="PUBLIC_0924_1020_a350f4cf.zip")
    args = ap.parse_args()
    meta = load()
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    pub = public_scores()
    pers_pub = pub["PUBLIC_0923_1253_9b883d70.zip"]
    inc_pub = pub.get(args.incumbent_zip, {})
    l2v0 = json.loads((ROOT / "models" / "l2v0_summary.json").read_text())
    cmp = json.loads((ROOT / "static" / "compare_P2P3.json").read_text())

    # ---- Part 1: calibration of local validators against the public incumbent-vs-persistence gain
    sysI = sorted(inc_pub)
    g_pub = np.array([inc_pub[s] - pers_pub[s] for s in sysI])
    g_pilot = np.array([l2v0[s]["cv_l2"] - l2v0[s]["cv_persistence"] for s in sysI])
    g_long = np.array([cmp[s]["E103"]["arms"]["L"]["l2"] - cmp[s]["E103"]["arms"]["L"]["persistence"] for s in sysI])
    g_all = np.array([np.mean([a["l2"] - a["persistence"] for e in cmp[s].values() for a in e["arms"].values()]) for s in sysI])
    print("PART 1  calibration: local signal for (L2 v0 - persistence) vs PUBLIC gain")
    print(f"{'system':17s} {'public':>8s} {'pilotCV':>8s} {'longrun':>8s} {'allarms':>8s}")
    for i, s in enumerate(sysI):
        print(f"{s:17s} {g_pub[i]:+8.3f} {g_pilot[i]:+8.3f} {g_long[i]:+8.3f} {g_all[i]:+8.3f}")
    for name, g in (("pilot-CV", g_pilot), ("long-run saved prediction", g_long), ("all-arms saved prediction", g_all)):
        print(f"  {name:28s} sign agreement {int(np.sum(np.sign(g) == np.sign(g_pub)))}/{len(sysI)}  Spearman {spearman(g, g_pub):+.2f}")
    lp = np.array([cmp[s]["E103"]["arms"]["L"]["persistence"] for s in sysI])
    pp = np.array([pers_pub[s] for s in sysI])
    print(f"  level check: local persistence (long run) vs public persistence Spearman {spearman(lp, pp):+.2f} "
          f"(levels differ because our sigma_proxy != organizer sigma)")

    # ---- Part 2: candidate vs incumbent on identical out-of-sample folds
    print(f"\nPART 2  candidate {args.candidate} vs uploaded incumbent (pilot fold excluded)")
    out = {}
    rng = np.random.default_rng(0)
    for s in SYSTEMS:
        cand = json.loads((ROOT / "models" / s / args.candidate / "model.json").read_text())
        inc_path = ROOT / "models" / s / "l2v0" / "model.json"
        inc = json.loads(inc_path.read_text()) if s in inc_pub else None
        folds, sigma = candidate_fold_scores(s, meta[s], census, cand)
        c = np.array([f[4] for f in folds])
        i = np.array([incumbent_score(inc, f[2], f[3], sigma, meta[s]["observables"]) for f in folds])
        p = np.array([incumbent_score(None, f[2], f[3], sigma, meta[s]["observables"]) for f in folds])
        fc = np.array([f[0] == "fc" for f in folds])
        gain = c - i
        boot = np.array([rng.choice(gain, len(gain)).mean() for _ in range(2000)])
        out[s] = {"cand": round(float(c.mean()), 4), "inc": round(float(i.mean()), 4), "pers": round(float(p.mean()), 4),
                  "cand_fc": round(float(c[fc].mean()), 4), "inc_fc": round(float(i[fc].mean()), 4), "pers_fc": round(float(p[fc].mean()), 4),
                  "cand_loro": round(float(c[~fc].mean()), 4), "inc_loro": round(float(i[~fc].mean()), 4),
                  "gain": round(float(gain.mean()), 4), "gain_fc": round(float(gain[fc].mean()), 4), "p_gain_pos": round(float((boot > 0).mean()), 3),
                  "incumbent": "L2 v0 (uploaded)" if inc else "persistence", "arch": cand.get("mode", "corridor"),
                  "public_incumbent": inc_pub.get(s, pers_pub[s]), "public_persistence": pers_pub[s]}
        o = out[s]
        print(f"{s:17s} [{o['arch'][:11]:11s}] cand {o['cand']:.3f} vs inc {o['inc']:.3f} (pers {o['pers']:.3f}) | "
              f"FC {o['cand_fc']:.3f}/{o['inc_fc']:.3f}/{o['pers_fc']:.3f} | LORO {o['cand_loro']:.3f}/{o['inc_loro']:.3f} | "
              f"gain {o['gain']:+.3f} (FC {o['gain_fc']:+.3f}) P>0 {o['p_gain_pos']:.2f} | public inc {o['public_incumbent']:.4f}")
    (ROOT / "static" / f"calibration_{args.candidate}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
