"""Recalibrate model promotion against the public L2 v1 outcome (plan §7, §10.1). Read-only, 0 credits.

  .venv/bin/python src/recalibrate.py        # -> static/recalibration_v1.json (+ printed tables)

Public truth: persistence, L2 v0 (pilot-only corridor) and L2 v1 per system, from subs/ledger.jsonl.
Recipes are refitted per fold on the fold's training rows only (config = the exported one); the deployed v0
(pilot-only) is a fixed model, so folds that hold out the pilot skip it.

Validators (pre-specified; each is a fold family + a scoring mask):
  FC        train short runs + L[:k], score L[k:], k = 400/700/1000         (what promoted v1)
  LORO      each short run except the pilot, arm-wise, train on the rest    (what promoted v1)
  HOL       hold out the whole long run L, train on the short runs only; score L
              HOL-all | HOL-extrap (t >= longest training run) | HOL-corridor / HOL-offcorr sections
  LOEO      leave one EXPERIMENT out (both contrast arms together; pilot with the twin head dropped)
Diagnostics for the candidate causes: long-run overfit, schedule mismatch, category weighting, initial state,
per-control capacity, clipping, fold independence, and config-selection optimism.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import l2v1 as V  # noqa: E402
import ledger  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from recipes import L2Recipe, exported_spec, system_data  # noqa: E402
from schedules import category_mimic  # noqa: E402

RT = V.RT
SECTION_CAT = {"twin_head": "sustained", "interior_hold": "sustained", "r_anchor": "sustained",
               "recovery_ladder": "recovery", "oat_block": "composition", "aprbs": "composition"}
CORRIDOR = {"twin_head", "interior_hold", "r_anchor", "recovery_ladder"}      # corridor offset 0 in all 10
CATS = ("sustained", "order", "recovery", "composition")


# ------------------------------------------------------------------ public truth
def public_table():
    ev = ledger.read()
    built = {r["zip"]: r for r in ev if r["event"] == "built"}
    pub = {s: {} for s in SYSTEMS}
    for r in ev:
        if r["event"] == "scored" and r["phase"] == "public" and r.get("ok"):
            b = built[r["zip"]]
            pub[r["system"]]["pers" if b.get("persistence") else Path(b["source"]).name] = r["score"]
    return pub


# ------------------------------------------------------------------ recipes (shared with the gate)
def score(sd, pred, run, mask):
    return float(np.mean([V.s_score(pred[o][mask], run["y"][o][mask], sd["sigma"][o]) for o in sd["obs"]]))


def fit_recipe(spec, sd, train):
    return L2Recipe(spec).fit(sd, train)


def predict_fit(model, sd, run):
    return model(run)


exported_recipe = exported_spec


def v0_recipe(system):
    m = json.loads((ROOT / "models" / system / "l2v0" / "model.json").read_text())
    return {"arch": "corr", "cfg": {o: (v["variant"], v["alpha"]) for o, v in m["obs"].items()}}


# ------------------------------------------------------------------ folds
def build_folds(sd):
    L, short = sd["long"], sd["short"]
    n = len(L["actions"])
    t = np.arange(n)
    folds = []
    for k in V.FC_CUTS:
        folds.append({"family": "FC", "key": f"k{k}", "train": [(r, None) for r in short] + [(L, t < k)],
                      "test": L, "masks": {"main": t >= k}, "has_pilot": True})
    for r in short:
        if r["tag"] == "P1":
            continue
        folds.append({"family": "LORO", "key": r["tag"], "train": [(x, None) for x in sd["runs"] if x is not r],
                      "test": r, "masks": {"main": np.ones(len(r["actions"]), bool)}, "has_pilot": True})
    masks = {"main": np.ones(n, bool), "extrap": t >= sd["Hmax"], "nohead": t >= 120}   # L[:120] replays the pilot
    corr = np.zeros(n, bool)
    for name, a, b in sd["sections"]:
        masks[f"sec:{name}"] = (t >= a) & (t < b)
        if name in CORRIDOR:
            corr |= masks[f"sec:{name}"]
    masks["corridor"], masks["offcorr"] = corr, ~corr
    for c in ("sustained", "recovery", "composition"):
        masks[f"cat:{c}"] = np.any([masks[f"sec:{nm}"] for nm, *_ in sd["sections"] if SECTION_CAT[nm] == c], axis=0)
    folds.append({"family": "HOL", "key": "L", "train": [(r, None) for r in short], "test": L, "masks": masks,
                  "has_pilot": True})
    groups = sorted({r["tag"][:4] for r in short if r["tag"].startswith("E10")})
    for g in groups:
        held = [r for r in short if r["tag"].startswith(g)]
        for r in held:
            folds.append({"family": "LOEO", "key": r["tag"], "train": [(x, None) for x in sd["runs"] if x not in held],
                          "test": r, "masks": {"main": np.ones(len(r["actions"]), bool)}, "has_pilot": True,
                          "cat": "order"})
    pilot = next(r for r in short if r["tag"] == "P1")
    tr = [(x, None) for x in short if x is not pilot] + [(L, t >= 120)]      # twin head replays the pilot: drop it
    folds.append({"family": "LOEO", "key": "P1", "train": tr, "test": pilot,
                  "masks": {"main": np.ones(len(pilot["actions"]), bool)}, "has_pilot": False})
    return folds


def prefix_overlap(run, train):
    """Longest shared opening action sequence with any TRAINING rows (row masks respected)."""
    best = 0
    for x, m in train:
        k = 0
        while k < min(len(run["actions"]), len(x["actions"])) and run["actions"][k] == x["actions"][k] \
                and (m is None or m[k]):
            k += 1
        best = max(best, k)
    return best / len(run["actions"])


# ------------------------------------------------------------------ per-system evaluation
def evaluate(system, meta, census):
    sd = system_data(system, meta, census)
    v0_fixed = json.loads((ROOT / "models" / system / "l2v0" / "model.json").read_text())
    exp = exported_recipe(system)
    recipes = {"v1": exp, "v0refit": v0_recipe(system)}
    if exp["arch"] == "pc":
        recipes.update({"v1_no_y0": {**exp, "no_y0": True}, "v1_no_pcq": {**exp, "no_pcq": True},
                        "v1_filters_only": {**exp, "filters_only": True, "no_pcq": True},
                        "v1_alpha_x10": {**exp, "alpha_mult": 10.0}, "v1_alpha_x100": {**exp, "alpha_mult": 100.0},
                        "v1_no_slow": {**exp, "no_slow": True}})
    folds = build_folds(sd)
    rows = []
    for f in folds:
        test = f["test"]
        preds = {"pers": {o: np.full(len(test["actions"]), float(test["initial"][o])) for o in sd["obs"]}}
        if f["has_pilot"]:
            preds["v0"] = RT.forecast(v0_fixed, test["actions"], test["initial"])
        for name, rec in recipes.items():
            preds[name] = predict_fit(fit_recipe(rec, sd, f["train"]), sd, test)
        for mk, mask in f["masks"].items():
            if not mask.any():
                continue
            rows.append({"family": f["family"], "key": f["key"], "mask": mk, "n": int(mask.sum()),
                         "overlap": round(prefix_overlap(test, f["train"]), 3),
                         **{name: score(sd, p, test, mask) for name, p in preds.items()}})
    # config-selection optimism: rank of the exported v1 config among all 16 on HOL-extrap (per observable)
    rank = None
    if exp["arch"] == "pc":
        hol = next(f for f in folds if f["family"] == "HOL")
        test, mask = hol["test"], hol["masks"]["extrap"]
        cfgs = [(y0, pc, a) for y0 in (False, True) for pc in (0, V.N_PC) for a in V.ALPHAS]
        per_obs = {}
        for o in sd["obs"]:
            sc = {}
            for c in cfgs:
                m = fit_recipe({"arch": "pc", "cfg": {oo: c for oo in sd["obs"]}}, sd, hol["train"])
                p = predict_fit(m, sd, test)
                sc[c] = V.s_score(p[o][mask], test["y"][o][mask], sd["sigma"][o])
            order = sorted(sc, key=lambda c: -sc[c])
            per_obs[o] = {"rank_of_exported": order.index(tuple(exp["cfg"][o])) + 1, "of": len(cfgs),
                          "exported": round(sc[tuple(exp["cfg"][o])], 4), "best": round(sc[order[0]], 4),
                          "median": round(float(np.median(list(sc.values()))), 4)}
        rank = per_obs
    return sd, rows, rank


# ------------------------------------------------------------------ test-like schedule diagnostics
def mimic_diagnostics(sd, census):
    meta = sd["meta"]
    rng = np.random.default_rng(7)
    v0 = json.loads((ROOT / "models" / sd["system"] / "l2v0" / "model.json").read_text())
    v1 = json.loads((ROOT / "models" / sd["system"] / "l2v1" / "model.json").read_text())
    st = census[sd["system"]]["stats"]
    mu = {o: st[o]["mean"] for o in sd["obs"]}
    lo_init = {o: st[o]["mean"] - st[o]["sd"] for o in sd["obs"]}
    hi_init = {o: st[o]["mean"] + st[o]["sd"] for o in sd["obs"]}
    out = {}
    for cat in CATS:
        dis, y0s, clip1, clip0, off = [], [], [], [], []
        for _ in range(6):
            s = category_mimic(meta, cat, 4000, rng)
            p0 = RT.forecast(v0, s, mu)
            p1 = RT.forecast(v1, s, mu)
            dis.append(np.mean([np.mean(np.abs(p1[o] - p0[o])) / sd["sigma"][o] for o in sd["obs"]]))
            a, b = RT.forecast(v1, s, lo_init), RT.forecast(v1, s, hi_init)
            y0s.append(np.mean([np.mean(np.abs(a[o] - b[o])) / sd["sigma"][o] for o in sd["obs"]]))
            off.append(float(np.mean(corridor_offset(s, meta))))
            clip0.append(outside(RT.features(RT.corridor_coordinate(s, v0["controls"], v0["r"], v0["p"]), v0.get("period"))[1],
                                 v0["filt_min"], v0["filt_max"]))
            if v1.get("mode") == "per_control":
                clip1.append(outside(RT.features_v1(s, mu, v1, clip=False)[1], v1["clip_min"], v1["clip_max"]))
            else:
                clip1.append(outside(RT.features(RT.corridor_coordinate(s, v1["controls"], v1["r"], v1["p"]), v1.get("period"))[1],
                                     v1["filt_min"], v1["filt_max"]))
        out[cat] = {"v1_v0_disagree_sigma": round(float(np.mean(dis)), 3), "v1_y0_sensitivity_sigma": round(float(np.mean(y0s)), 3),
                    "v1_feature_outside_train": round(float(np.mean(clip1)), 3), "v0_feature_outside_train": round(float(np.mean(clip0)), 3),
                    "corridor_offset": round(float(np.mean(off)), 3)}
    L = sd["long"]
    out["long_run_sections_corridor_offset"] = {nm: round(float(np.mean(corridor_offset(L["actions"][a:b], meta))), 3)
                                                for nm, a, b in sd["sections"]}
    return out


def corridor_offset(actions, meta):
    moving = [c for c in meta["controls"] if abs(meta["p"][c] - meta["r"][c]) > 1e-12]
    lamc = np.array([[(float(a.get(c, meta["r"][c])) - meta["r"][c]) / (meta["p"][c] - meta["r"][c]) for c in moving]
                     for a in actions])
    return lamc.std(axis=1)


def outside(raw, lo, hi):
    lo, hi = np.array(lo), np.array(hi)
    span = np.maximum(hi - lo, 1e-9)
    return float(np.mean(np.any((raw < lo - 0.02 * span) | (raw > hi + 0.02 * span), axis=1)))


# ------------------------------------------------------------------ aggregation
VALIDATORS = {
    "FC+LORO (promoted v1)": lambda r: r["family"] in ("FC", "LORO") and r["mask"] == "main",
    "FC": lambda r: r["family"] == "FC",
    "LORO": lambda r: r["family"] == "LORO",
    "HOL-all": lambda r: r["family"] == "HOL" and r["mask"] == "main",
    "HOL-nohead": lambda r: r["family"] == "HOL" and r["mask"] == "nohead",
    "HOL-extrap": lambda r: r["family"] == "HOL" and r["mask"] == "extrap",
    "HOL-corridor": lambda r: r["family"] == "HOL" and r["mask"] == "corridor",
    "HOL-offcorr": lambda r: r["family"] == "HOL" and r["mask"] == "offcorr",
    "LOEO-short": lambda r: r["family"] == "LOEO",
}
PUBLIC_PAIRS = (("l2v1", "l2v0", "v1", "v0"), ("l2v0", "pers", "v0", "pers"), ("l2v1", "pers", "v1", "pers"))


def gain(rows, a, b, sel):
    rs = [r for r in rows if sel(r) and a in r and b in r]
    return float(np.mean([r[a] - r[b] for r in rs])) if rs else float("nan")


def auc(score, positive):
    pos, neg = score[positive], score[~positive]
    if not len(pos) or not len(neg):
        return float("nan")
    return float(np.mean([(p > q) + 0.5 * (p == q) for p in pos for q in neg]))


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def main():
    meta = load()
    census = json.loads((ROOT / "static" / "census_summary.json").read_text())
    pub = public_table()
    res = {}
    for s in SYSTEMS:
        sd, rows, rank = evaluate(s, meta[s], census)
        res[s] = {"rows": rows, "rank": rank, "mimic": mimic_diagnostics(sd, census), "Hmax": sd["Hmax"],
                  "arch_v1": exported_recipe(s)["arch"], "n_train_short": sum(len(r["actions"]) for r in sd["short"])}
        print(f"evaluated {s}", flush=True)

    # public-sign agreement per validator
    print("\n=== 1. Which validator predicts the PUBLIC sign? (v1-v0: 8 systems; v0-pers: 9; v1-pers: 9)")
    table = {}
    for vname, sel in VALIDATORS.items():
        agree, tot, detail = {}, {}, {}
        for pa, pb, la, lb in PUBLIC_PAIRS:
            k = f"{la}-{lb}"
            xs, ys = [], []
            for s in SYSTEMS:
                if pa in pub[s] and pb in pub[s]:
                    g = gain(res[s]["rows"], la, lb, sel)
                    if np.isnan(g):
                        continue
                    xs.append(g)
                    ys.append(pub[s][pa] - pub[s][pb])
                    detail.setdefault(k, {})[s] = (round(g, 4), round(ys[-1], 4))
            agree[k] = int(np.sum(np.sign(xs) == np.sign(ys)))
            tot[k] = len(xs)
            agree[f"const_{k}"] = int(max(np.sum(np.array(ys) > 0), np.sum(np.array(ys) < 0)))   # best constant guess
            agree[f"auc_{k}"] = round(auc(np.array(xs), np.array(ys) > 0), 2)
            if k == "v1-v0" and len(xs) > 2:
                agree["spearman_v1-v0"] = round(spearman(np.array(xs), np.array(ys)), 2)
        table[vname] = {"agree": agree, "n": tot, "detail": detail}
        print(f"  {vname:24s} v1-v0 {agree['v1-v0']}/{tot['v1-v0']} (constant guess {agree['const_v1-v0']}, "
              f"AUC {agree['auc_v1-v0']:.2f}, rho {agree.get('spearman_v1-v0', float('nan')):+.2f})"
              f" | v0-pers {agree['v0-pers']}/{tot['v0-pers']} | v1-pers {agree['v1-pers']}/{tot['v1-pers']}")
    print("\n  per-system v1-v0: public | " + " | ".join(VALIDATORS))
    for s in SYSTEMS:
        if "l2v1" in pub[s] and "l2v0" in pub[s]:
            line = " ".join(f"{gain(res[s]['rows'], 'v1', 'v0', sel):+.3f}" for sel in VALIDATORS.values())
            print(f"  {s:17s} {pub[s]['l2v1'] - pub[s]['l2v0']:+.4f} | {line}")

    # hypotheses
    print("\n=== 2. Ablations of the v1 recipe on the out-of-run validator (HOL-extrap), gain vs deployed v0")
    abl = ("v1", "v1_no_y0", "v1_no_pcq", "v1_filters_only", "v1_alpha_x10", "v1_alpha_x100", "v1_no_slow", "v0refit")
    print(f"  {'system':17s} {'pub v1-v0':>9s} " + " ".join(f"{a:>15s}" for a in abl))
    for s in SYSTEMS:
        sel = VALIDATORS["HOL-extrap"]
        pv = pub[s]["l2v1"] - pub[s]["l2v0"] if "l2v1" in pub[s] and "l2v0" in pub[s] else float("nan")
        print(f"  {s:17s} {pv:+9.4f} " + " ".join(f"{gain(res[s]['rows'], a, 'v0', sel):+15.3f}" for a in abl))
    print("  same ablations on FC (in-run): if dropping slow filters shrinks the FC gain but not HOL, they carry in-run leakage")
    for s in SYSTEMS:
        sel = VALIDATORS["FC"]
        print(f"  {s:17s} {'':9s} " + " ".join(f"{gain(res[s]['rows'], a, 'v0', sel):+15.3f}" for a in abl))

    print("\n=== 3. Section / category gains (HOL, v1 - v0) and FC vs HOL")
    for s in SYSTEMS:
        rows = res[s]["rows"]
        secs = {r["mask"][4:]: round(r["v1"] - r["v0"], 3) for r in rows if r["family"] == "HOL" and r["mask"].startswith("sec:")}
        cats = {r["mask"][4:]: round(r["v1"] - r["v0"], 3) for r in rows if r["family"] == "HOL" and r["mask"].startswith("cat:")}
        order = gain(rows, "v1", "v0", VALIDATORS["LOEO-short"])
        print(f"  {s:17s} FC {gain(rows, 'v1', 'v0', VALIDATORS['FC']):+.3f} HOL {gain(rows, 'v1', 'v0', VALIDATORS['HOL-all']):+.3f} "
              f"| cats {cats} order(LOEO) {order:+.3f} | secs {secs}")

    print("\n=== 4. Fold independence: LORO (arm-wise) vs LOEO (experiment-wise) and prefix overlap")
    for s in SYSTEMS:
        rows = res[s]["rows"]
        ov = {r["key"]: r["overlap"] for r in rows if r["family"] == "LORO"}
        print(f"  {s:17s} LORO v1-v0 {gain(rows, 'v1', 'v0', VALIDATORS['LORO']):+.3f}  LOEO {gain(rows, 'v1', 'v0', VALIDATORS['LOEO-short']):+.3f}"
              f"  held-out prefix overlap {ov}")

    print("\n=== 5. Test-like schedules (category generators, 4,000 steps): v1/v0 disagreement, y0 sensitivity, support")
    for s in SYSTEMS:
        m = res[s]["mimic"]
        print(f"  {s:17s} " + " | ".join(f"{c[:4]} dis {m[c]['v1_v0_disagree_sigma']:.2f} y0 {m[c]['v1_y0_sensitivity_sigma']:.2f} "
                                        f"out1 {m[c]['v1_feature_outside_train']:.2f} out0 {m[c]['v0_feature_outside_train']:.2f} off {m[c]['corridor_offset']:.2f}"
                                        for c in CATS))
        print(f"  {'':17s} long-run corridor offset by section {m['long_run_sections_corridor_offset']}")

    print("\n=== 6. Config-selection optimism: rank of the exported per-observable config among 16 on HOL-extrap")
    for s in SYSTEMS:
        if res[s]["rank"]:
            print(f"  {s:17s} " + "; ".join(f"{o} {v['rank_of_exported']}/{v['of']} (exp {v['exported']:.3f} med {v['median']:.3f} best {v['best']:.3f})"
                                            for o, v in res[s]["rank"].items()))
    out = {"public": pub, "validators": table,
           "systems": {s: {k: v for k, v in r.items() if k != "rows"} | {"rows": r["rows"]} for s, r in res.items()}}
    (ROOT / "static" / "recalibration_v1.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
