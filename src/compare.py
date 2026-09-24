"""Compare every executed P2/P3 experiment with the prediction saved BEFORE it ran (predict-before-observe).

  .venv/bin/python src/compare.py --model l2v0     # -> static/compare_P2P3.json, systems/<sys>/plots/E10x.png,
                                                   #    appended dated findings in systems/<sys>/notes.md
Per arm      : proxy score s = mean 1/(1+|e|/sigma_proxy) of the saved L2 prediction and of persistence
               (arm's own noisy initial) against the noisy readings.
Per contrast : observed A-B difference vs the L2 null A-B difference on 20-tick window means; an effect
               'beyond the null' needs max |dObs - dPred| > 0.1 sigma_proxy (plan §5 rule 1). For fixed-state
               systems the identical-action prefix of the two arms is a replicate / y0-irrelevance check.
Long run     : per-section scores; twin head (pilot's first 120 actions from the opposite y0) vs pilot:
               |difference| in sigma_n units over t=1-20 / 21-60 / 61-120 (y0 memory; replicate check).
"""
import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import DATA, read_jsonl  # noqa: E402
from kitmeta import ROOT, SYSTEMS, load  # noqa: E402
from pilot_report import load_pilot  # noqa: E402
from schedules import FIXED_STATE  # noqa: E402

WIN = 20


def observed(system, run_id):
    oks = sorted((r for r in read_jsonl(DATA / "runs" / system / f"{run_id}.jsonl") if r["kind"] == "ok"), key=lambda r: r["t"])
    return oks


def s_score(pred, truth, sigma):
    return float(np.mean(1.0 / (1.0 + np.abs(pred - truth) / sigma)))


def win_means(x):
    n = len(x) // WIN
    return x[: n * WIN].reshape(n, WIN).mean(axis=1)


def common_prefix(a, b):
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return k


def analyze(system, meta, model_version):
    metrics = json.loads((ROOT / "models" / system / model_version / "metrics.json").read_text())
    psum = json.loads((ROOT / "static" / "pilot_summary.json").read_text())[system]["observables"]
    obs = meta["observables"]
    sig = {o: metrics[o]["sigma_proxy"] for o in obs}
    sn = {o: max(psum[o]["sigma_n"], 1e-9) for o in obs}
    exp_dir = ROOT / "systems" / system / "experiments"
    res = {}
    figs = []
    for exp_id in ("E101", "E102", "E103"):
        spec = json.loads((exp_dir / f"{exp_id}.json").read_text())
        arms = {}
        for arm, run in spec["runs"].items():
            oks = observed(system, run["run_id"])
            y = {o: np.array([float(r["observation"][o]) for r in oks]) for o in obs}
            pred = dict(np.load(exp_dir / f"{exp_id}_pred_{arm}.npz"))
            init = run["initial"]
            arms[arm] = {"y": y, "pred": pred, "initial": init,
                         "l2": {o: s_score(pred[o], y[o], sig[o]) for o in obs},
                         "persist": {o: s_score(np.full(len(y[o]), float(init[o])), y[o], sig[o]) for o in obs}}
        entry = {"name": spec["name"], "kind": spec["kind"],
                 "arms": {a: {"l2": round(float(np.mean(list(v["l2"].values()))), 4),
                              "persistence": round(float(np.mean(list(v["persist"].values()))), 4),
                              "l2_by_obs": {o: round(s, 3) for o, s in v["l2"].items()}} for a, v in arms.items()}}
        if {"A", "B"} <= set(arms):
            A, B = arms["A"], arms["B"]
            eff = {}
            for o in obs:
                d_obs = win_means(A["y"][o] - B["y"][o])
                d_pred = win_means(A["pred"][o] - B["pred"][o])
                eff[o] = round(float(np.max(np.abs(d_obs - d_pred)) / sig[o]), 3)
            entry["effect_beyond_null_sigma"] = eff
            entry["effect_detected"] = [o for o, v in eff.items() if v > 0.1]
            ranges = json.loads((ROOT / "static" / "census_summary.json").read_text())[system]["stats"]
            entry["y0_mismatch_rel"] = {o: round(abs(float(A["initial"][o]) - float(B["initial"][o]))
                                                 / max(1e-9, ranges[o]["quantiles"]["max"] - ranges[o]["quantiles"]["min"]), 3) for o in obs}
            k = common_prefix(spec["arms"]["A"]["actions"], spec["arms"]["B"]["actions"])
            entry["identical_prefix_steps"] = k
            if k >= 5:
                entry["prefix_diff_sigma_n"] = {o: round(float(np.mean(np.abs(A["y"][o][:k] - B["y"][o][:k])) / sn[o]), 2) for o in obs}
        if spec["kind"] == "long_run":
            L = arms["L"]
            secs, t0 = {}, 0
            for sec in spec["sections"]:
                sl = slice(t0, t0 + sec["length"])
                secs[sec["name"]] = round(float(np.mean([s_score(L["pred"][o][sl], L["y"][o][sl], sig[o]) for o in obs])), 4)
                t0 += sec["length"]
            entry["section_l2"] = secs
            head, poks = load_pilot(system)
            py = {o: np.array([float(r["observation"][o]) for r in poks])[:120] for o in obs}
            twin = {}
            for o in obs:
                d = np.abs(L["y"][o][:120] - py[o]) / sn[o]
                twin[o] = {"t1_20": round(float(d[:20].mean()), 1), "t21_60": round(float(d[20:60].mean()), 1),
                           "t61_120": round(float(d[60:120].mean()), 1),
                           "y0_pilot": round(float(head["initial"][o]), 3), "y0_twin": round(float(L["initial"][o]), 3)}
            entry["twin_head_vs_pilot_sigma_n"] = twin
            if system == "reservoir":
                a, b = L["y"]["inflow"][:120], py["inflow"]
                entry["inflow_phase_locked_corr"] = round(float(np.corrcoef(a, b)[0, 1]), 3)
        res[exp_id] = entry
        # plot
        n_obs = len(obs)
        fig, axes = plt.subplots(n_obs, len(arms), figsize=(4.2 * len(arms) + (6 if spec["kind"] == "long_run" else 0), 1.9 * n_obs),
                                 squeeze=False)
        for j, (arm, v) in enumerate(arms.items()):
            for i, o in enumerate(obs):
                ax = axes[i, j]
                ax.plot(v["y"][o], lw=0.8, color="#1f5f8b", label="observed")
                ax.plot(v["pred"][o], lw=0.9, color="#d9822b", ls="--", label="L2 v0 (saved before run)")
                if spec["kind"] == "long_run":
                    t0 = 0
                    for sec in spec["sections"]:
                        t0 += sec["length"]
                        ax.axvline(t0, color="#999", lw=0.5)
                ax.set_ylabel(o, fontsize=7)
                ax.tick_params(labelsize=6)
            axes[0, j].set_title(f"{system} {exp_id}{arm}: {spec['name'][:60]}", fontsize=7)
        axes[0, 0].legend(fontsize=6)
        fig.tight_layout()
        out = ROOT / "systems" / system / "plots" / f"{exp_id}.png"
        fig.savefig(out, dpi=90)
        plt.close(fig)
        figs.append(out)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="l2v0")
    args = ap.parse_args()
    meta = load()
    allres = {}
    for s in SYSTEMS:
        allres[s] = analyze(s, meta[s], args.model)
    (ROOT / "static" / "compare_P2P3.json").write_text(json.dumps(allres, indent=1))
    for s, r in allres.items():
        print(f"\n=== {s} {'(fixed-state)' if s in FIXED_STATE else ''}")
        for e, v in r.items():
            arms = " ".join(f"{a}: L2 {x['l2']:.3f} / pers {x['persistence']:.3f}" for a, x in v["arms"].items())
            line = f"  {e} {v['name'][:58]:58s} {arms}"
            if "effect_beyond_null_sigma" in v:
                line += f" | beyond-null {v['effect_beyond_null_sigma']} detected={v['effect_detected']}"
                if "prefix_diff_sigma_n" in v:
                    line += f" | prefix{v['identical_prefix_steps']} diff/σn {v['prefix_diff_sigma_n']}"
                line += f" | y0 mismatch {v['y0_mismatch_rel']}"
            print(line)
            if "section_l2" in v:
                print(f"     sections L2: {v['section_l2']}")
                print(f"     twin vs pilot (|Δ|/σn t1-20/21-60/61-120): " +
                      "; ".join(f"{o} {x['t1_20']}/{x['t21_60']}/{x['t61_120']} (y0 {x['y0_pilot']}→{x['y0_twin']})"
                                for o, x in v["twin_head_vs_pilot_sigma_n"].items()))
                if "inflow_phase_locked_corr" in v:
                    print(f"     reservoir inflow twin-vs-pilot correlation: {v['inflow_phase_locked_corr']}")


if __name__ == "__main__":
    main()
