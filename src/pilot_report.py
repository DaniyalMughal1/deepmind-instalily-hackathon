"""Analyze the P1 pilots (r -> p -> r): settle times, drift, noise, memory, G1 scale class, plots.

  .venv/bin/python src/pilot_report.py      # -> static/pilot_summary.json, systems/<sys>/plots/pilot.png,
                                            #    plots/pilots_overview.png
Definitions (per observable):
  sigma_n   measurement noise: 1.4826 * MAD(first differences) / sqrt(2), median over the three hold tails
  plateau   mean of the last 15 steps of a segment
  tau90     steps after a switch until the series stays within max(10% of the step size, 3 sigma_n) of the plateau
  drift     least-squares slope over the last 40 steps of a segment, per 100 steps; 'significant' if
            |drift| > 3 SE and > 0.1 * sigma_proxy (sigma_proxy = std of the observable over the pilot)
  dead      first step after r->p where the reading leaves the r1 plateau by > 4 sigma_n (1 = same-tick response)
  memory    (r2 plateau - r1 plateau) in units of sigma_n and of the p-r step size
G1: SLOW if any moving observable drifts significantly at the end of any hold; FAST if every moving observable
has tau90 < 30 after both switches; MEDIUM otherwise.
"""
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
from schedules import PILOT_SEGMENTS  # noqa: E402


def load_pilot(system):
    for wal in (DATA / "runs" / system).glob("*.jsonl"):
        log = read_jsonl(wal)
        head = next((r for r in log if r["kind"] == "header"), None)
        if head and head.get("exp_id") == "P1":
            oks = sorted((r for r in log if r["kind"] == "ok"), key=lambda r: r["t"])
            return head, oks
    return None, None


def noise_sd(x):
    d = np.diff(x)
    return float(1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2)) if len(d) > 3 else float("nan")


def slope(x):
    t = np.arange(len(x), dtype=float)
    A = np.vstack([t, np.ones_like(t)]).T
    coef, res, *_ = np.linalg.lstsq(A, x, rcond=None)
    resid = x - A @ coef
    se = np.sqrt(resid.var(ddof=2) / ((t - t.mean()) ** 2).sum()) if len(x) > 3 else np.inf
    return float(coef[0]), float(se)


def tau90(seg, plateau, step, sn):
    band = max(0.1 * abs(step), 3 * sn)
    outside = np.where(np.abs(seg - plateau) > band)[0]
    return int(outside[-1] + 1) if len(outside) else 0


def analyze(system, meta):
    head, oks = load_pilot(system)
    if head is None:
        return None
    a, b, c = PILOT_SEGMENTS[meta["prior_class"]]
    obs = meta["observables"]
    y = {o: np.array([float(r["observation"][o]) for r in oks]) for o in obs}
    y0 = {o: float(head["initial"][o]) for o in obs}
    segs = {"r1": slice(0, a), "p": slice(a, a + b), "r2": slice(a + b, a + b + c)}
    out = {"run_id": head["run_id"], "initial": y0, "segments": [a, b, c], "observables": {}}
    for o in obs:
        x = y[o]
        tails = [x[s][-30:] for s in segs.values()]
        sn = float(np.nanmedian([noise_sd(t) for t in tails]))
        proxy = float(np.std(x))
        plate = {k: float(np.mean(x[s][-15:])) for k, s in segs.items()}
        step_up = plate["p"] - plate["r1"]
        step_dn = plate["r2"] - plate["p"]
        moving = abs(step_up) > max(4 * sn, 0.02 * (abs(plate["r1"]) + 1e-9))
        drift = {}
        for k, s in segs.items():
            m, se = slope(x[s][-40:])
            drift[k] = {"per100": m * 100, "se100": se * 100,
                        "significant": bool(abs(m) > 3 * se and abs(m * 100) > 0.1 * proxy)}
        dev = np.abs(x[segs["p"]] - plate["r1"]) > 4 * sn
        dead = int(np.argmax(dev) + 1) if dev.any() else None
        overshoot_up = float(np.max(np.sign(step_up) * (x[segs["p"]] - plate["p"]))) if moving else 0.0
        overshoot_dn = float(np.max(np.sign(step_dn) * (x[segs["r2"]] - plate["r2"]))) if moving else 0.0
        out["observables"][o] = {
            "sigma_n": sn, "sigma_proxy": proxy, "plateaus": plate, "step_up": step_up, "step_down": step_dn,
            "moving": bool(moving),
            "tau90_up": tau90(x[segs["p"]], plate["p"], step_up, sn),
            "tau90_down": tau90(x[segs["r2"]], plate["r2"], step_dn, sn),
            "tau90_reset": tau90(x[segs["r1"]], plate["r1"], plate["r1"] - y0[o], sn),
            "drift": drift, "dead_time": dead,
            "overshoot_up_rel": overshoot_up / abs(step_up) if moving and step_up else 0.0,
            "overshoot_down_rel": overshoot_dn / abs(step_dn) if moving and step_dn else 0.0,
            "memory_sigma": (plate["r2"] - plate["r1"]) / sn if sn > 0 else float("nan"),
            "memory_rel_step": (plate["r2"] - plate["r1"]) / step_up if moving and step_up else float("nan"),
            "reset_transient": plate["r1"] - y0[o],
            "min": float(x.min()), "max": float(x.max()),
        }
    mv = [v for v in out["observables"].values() if v["moving"]]
    drifting = [o for o, v in out["observables"].items()
                if any(v["drift"][k]["significant"] for k in ("r1", "p", "r2"))]
    if drifting:
        klass = "SLOW"
    elif mv and all(v["tau90_up"] < 30 and v["tau90_down"] < 30 for v in mv):
        klass = "FAST"
    else:
        klass = "MEDIUM"
    out["g1_class"] = klass
    out["drifting_observables"] = drifting
    out["series"] = {o: y[o].tolist() for o in obs}
    return out


def plot(system, res, ax_row=None):
    obs = list(res["observables"])
    a, b, c = res["segments"]
    fig = None
    if ax_row is None:
        fig, ax_row = plt.subplots(len(obs), 1, figsize=(10, 2.2 * len(obs)), sharex=True)
        ax_row = np.atleast_1d(ax_row)
    for ax, o in zip(ax_row, obs):
        x = np.array(res["series"][o])
        t = np.arange(1, len(x) + 1)
        ax.axvspan(a + 0.5, a + b + 0.5, color="#f4c7c3", alpha=0.5, lw=0)
        ax.plot(t, x, lw=0.9, color="#1f5f8b")
        ax.scatter([0], [res["initial"][o]], color="k", s=10, zorder=3)
        v = res["observables"][o]
        for k, (s0, s1) in {"r1": (1, a), "p": (a + 1, a + b), "r2": (a + b + 1, a + b + c)}.items():
            ax.hlines(v["plateaus"][k], s0, s1, colors="#d9822b", lw=1, linestyles="--")
        ax.set_ylabel(o, fontsize=8)
        ax.tick_params(labelsize=7)
    ax_row[0].set_title(f"{system}  [{res['g1_class']}]  r→p→r pilot (pink = pulse p)", fontsize=9)
    if fig:
        fig.tight_layout()
        return fig


def main():
    meta = load()
    summary = {}
    for s in SYSTEMS:
        res = analyze(s, meta[s])
        if res is None:
            print(f"{s}: no pilot yet")
            continue
        summary[s] = res
        d = ROOT / "systems" / s / "plots"
        d.mkdir(parents=True, exist_ok=True)
        fig = plot(s, res)
        fig.savefig(d / "pilot.png", dpi=110)
        plt.close(fig)
    # overview: one column per system, observables stacked
    n = len(summary)
    rows = max(len(r["observables"]) for r in summary.values())
    fig, axes = plt.subplots(rows, n, figsize=(3.2 * n, 1.9 * rows), squeeze=False)
    for j, (s, res) in enumerate(summary.items()):
        obs = list(res["observables"])
        plot(s, res, axes[: len(obs), j])
        axes[0, j].set_title(f"{s}\n[{res['g1_class']}]", fontsize=8)
        for i in range(len(obs), rows):
            axes[i, j].axis("off")
    fig.tight_layout()
    (ROOT / "plots").mkdir(exist_ok=True)
    fig.savefig(ROOT / "plots" / "pilots_overview.png", dpi=90)
    slim = {s: {k: v for k, v in r.items() if k != "series"} for s, r in summary.items()}
    (ROOT / "static" / "pilot_summary.json").write_text(json.dumps(slim, indent=2) + "\n")
    for s, r in summary.items():
        print(f"\n{s}  G1={r['g1_class']}  drifting={r['drifting_observables']}")
        for o, v in r["observables"].items():
            dr = v["drift"]
            print(f"  {o:18s} σn={v['sigma_n']:.3g} r1={v['plateaus']['r1']:.4g} p={v['plateaus']['p']:.4g} "
                  f"r2={v['plateaus']['r2']:.4g} move={'Y' if v['moving'] else 'n'} dead={v['dead_time']} "
                  f"τ90 reset/up/down={v['tau90_reset']}/{v['tau90_up']}/{v['tau90_down']} "
                  f"ovs={v['overshoot_up_rel']:.2f}/{v['overshoot_down_rel']:.2f} "
                  f"mem={v['memory_sigma']:.1f}σ ({v['memory_rel_step']:.2f}×step) "
                  f"drift/100 r1={dr['r1']['per100']:.3g}{'*' if dr['r1']['significant'] else ''} "
                  f"p={dr['p']['per100']:.3g}{'*' if dr['p']['significant'] else ''} "
                  f"r2={dr['r2']['per100']:.3g}{'*' if dr['r2']['significant'] else ''}")


if __name__ == "__main__":
    main()
