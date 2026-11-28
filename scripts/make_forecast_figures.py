"""Regenerate the README's forecast figures and header from real simulator readings.

    GT_DATA_DIR=/path/to/private/data python scripts/make_forecast_figures.py

Needs the raw simulator logs, which are not published (docs/DATA.md). Every forecast drawn here
was committed to git before the readings it is compared against were collected; see
scripts/forecast_data.py for the exact commits and timestamps.

Outputs:
  assets/hero.svg                         animated header (forecast line draws over the readings)
  assets/hero.png                         static version of the same header
  assets/figures/prereg_forecasts.png     10 systems, pre-registered forecast vs the long run
  assets/figures/heldout_scores.png       held-out proxy scores vs persistence, two windows
  assets/figures/score_vs_horizon.png     per-step proxy score along the long run
"""
from __future__ import annotations

import argparse
import io
import json
import re

import matplotlib.pyplot as plt
import numpy as np

import figstyle as fs
import forecast_data as fd
from make_figures import LABEL, baseline_and_final

PANELS = [  # one observable per system: the most dynamic one, failures included
    ("reservoir", "level"), ("market", "price"), ("wildlife", "prey_north"), ("hospital_queue", "queue"),
    ("traffic", "speed_a"), ("ad_auction", "conversions"), ("epidemic", "daily_cases"),
    ("power_grid", "renewable_share"), ("social_contagion", "adopters_a"), ("supply_chain", "inventory_retail"),
]
OBS_LABEL = {"level": "water level", "price": "price", "prey_north": "prey, north", "queue": "patients queued",
             "speed_a": "route A speed", "conversions": "conversions", "daily_cases": "daily cases",
             "renewable_share": "renewable share", "adopters_a": "adopters, community A",
             "inventory_retail": "retail inventory"}


# ---------------------------------------------------------------- header
def hero(data):
    base, final = baseline_and_final()
    mb, mf = np.mean(list(base.values())), np.mean(list(final.values()))
    lr = fd.long_run("reservoir", data)
    t, y, p = lr["t"], lr["y"]["level"], lr["pred"]["level"]
    sc = fd.tick_score(p, y, fd.sigma_proxy("reservoir")["level"]).mean()

    fs.apply()
    plt.rcParams["svg.fonttype"] = "path"
    fig = plt.figure(figsize=(12.8, 6.4))
    fig.text(0.055, 0.905, "Black-Box System Identification", fontsize=30, fontweight="semibold", color=fs.INK)
    fig.text(0.055, 0.835, "Google DeepMind × InstaLILY Hackathon  ·  Toronto 2026", fontsize=13.5,
             color=fs.INK_2)
    fig.text(0.055, 0.775, "Top 10  ·  Invited to present at the finalist Demo Day", fontsize=13.5,
             color=fs.ORANGE, fontweight="medium")

    stats = [(f"+{(mf / mb - 1) * 100:.0f}%", "relative gain in mean\npublic score"),
             (f"{mb:.2f} → {mf:.2f}", "mean public score,\nbaseline → final"),
             ("10", "black-box simulators,\n2,000 research steps each"),
             ("4,000", "steps forecast open-loop,\n40 hidden episodes each")]
    for i, (big, small) in enumerate(stats):
        x = 0.055 + i * 0.225
        fig.text(x, 0.615, big, fontsize=26, fontweight="semibold", color=fs.ORANGE if i == 0 else fs.INK)
        fig.text(x, 0.585, small, fontsize=10, color=fs.INK_2, linespacing=1.35, va="top")

    ax = fig.add_axes([0.055, 0.08, 0.89, 0.3])
    ax.plot(t, y, color=fs.INK, lw=0.8, alpha=0.85, label="Simulator readings (noisy)")
    (line,) = ax.plot(t, p, color=fs.ORANGE, lw=2.0, label="Forecast, committed before the run started")
    line.set_gid("forecast")
    ax.set_xlim(0, t[-1])
    ax.grid(axis="x", visible=False)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xticks([0, 300, 600, 900, 1150], ["0", "300", "600", "900", "1,150 steps"], fontsize=9.5)
    ax.legend(loc="lower right", ncol=2, fontsize=9.5, handlelength=1.6, bbox_to_anchor=(1.0, 1.04))
    fig.text(0.055, 0.405, f"Reservoir water level: a 1,150-step experiment the model never saw "
                          f"(proxy score {sc:.2f})", fontsize=10, color=fs.INK_2)

    fig.savefig(fs.ROOT / "assets" / "hero.png", dpi=150, facecolor=fs.BG)
    buf = io.StringIO()
    fig.savefig(buf, format="svg", facecolor=fs.BG)
    plt.close(fig)
    svg = buf.getvalue()
    # animate the forecast line: it draws itself once, left to right; static if motion is reduced
    style = ("<style>#forecast path{stroke-dasharray:1;stroke-dashoffset:0;"
             "animation:draw 3.2s cubic-bezier(.45,0,.2,1) .3s both}"
             "@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}"
             "@media (prefers-reduced-motion:reduce){#forecast path{animation:none}}</style>")
    svg = svg.replace("<defs>", style + "<defs>", 1)
    svg = re.sub(r'(<g id="forecast">\s*<path )', r'\1pathLength="1" ', svg, count=1)
    assert 'pathLength="1"' in svg, "forecast path not found in SVG"
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    (fs.ROOT / "assets" / "hero.svg").write_text(svg)


# ---------------------------------------------------------------- small multiples
def prereg_forecasts(data):
    fs.apply()
    fig, axs = plt.subplots(5, 2, figsize=(11, 13.8))
    fig.subplots_adjust(left=0.07, right=0.97, top=0.87, bottom=0.06, hspace=0.62, wspace=0.16)
    for ax, (s, o) in zip(axs.flat, PANELS):
        lr = fd.long_run(s, data)
        sg = fd.sigma_proxy(s)[o]
        m = fd.tick_score(lr["pred"][o], lr["y"][o], sg).mean()
        q = fd.tick_score(lr["persist"][o], lr["y"][o], sg).mean()
        ax.plot(lr["t"], lr["y"][o], color=fs.INK, lw=0.6, alpha=0.8)
        ax.plot(lr["t"], lr["pred"][o], color=fs.ORANGE, lw=1.5)
        ax.set_title(f"{LABEL[s]} · {OBS_LABEL[o]}", loc="left", fontsize=11, color=fs.INK, pad=16)
        ax.text(0, 1.02, f"forecast {m:.2f}   persistence {q:.2f}", transform=ax.transAxes, fontsize=8.5,
                color=fs.INK_2)
        ax.set_xlim(0, 1150)
        ax.set_xticks([0, 400, 800, 1150])
        ax.tick_params(labelsize=8.5)
        ax.grid(axis="x", visible=False)
    fs.title(fig, "Forecasts written down before the experiment ran",
             "Orange: pre-registered L2 v0 forecast, fit only on a 280–350-step pilot. "
             "Off-white: the 1,150-step run it never saw.", y=0.975)
    fig.text(0.055, 0.925, "Numbers are per-observable proxy scores (1 = perfect). "
             "Supply chain's retail stock is the clearest miss; it motivated the stock-flow layers.",
             fontsize=10, color=fs.INK_2)
    fs.footnote(fig, "Source: systems/<sys>/experiments/E103_pred_L.npz (commit c6c3eba, 10:21) vs the E103L "
                     "readings (runs started 10:25–10:33, 2026-09-24).", y=0.012)
    return fs.save(fig, "prereg_forecasts.png", dpi=150)


# ---------------------------------------------------------------- held-out scores
def heldout_scores(data):
    rows = []
    for s in fd.SYSTEMS:
        obs = fd.META[s]["observables"]
        sg = fd.sigma_proxy(s)
        lr = fd.long_run(s, data)
        w = fd.w1_segment(s, data)
        rows.append((s, fd.mean_score(lr["persist"], lr["y"], sg, obs), fd.mean_score(lr["pred"], lr["y"], sg, obs),
                     fd.mean_score(w["persist"], w["y"], sg, obs), fd.mean_score(w["pred"], w["y"], sg, obs),
                     len(w["t"])))
    rows.sort(key=lambda r: r[4])
    fs.apply()
    fig = plt.figure(figsize=(11, 6.4))
    axes = [fig.add_axes([0.17, 0.13, 0.37, 0.58]), fig.add_axes([0.6, 0.13, 0.37, 0.58])]
    titles = ["Long run, steps 1–1,150\npre-registered L2 v0 (fit on the pilot only)",
              "Continuation, steps 1,151–1,325\nsealed forecast from the 2026-09-26 best model"]
    y = np.arange(len(rows))
    for k, ax in enumerate(axes):
        a = np.array([r[1 + 2 * k] for r in rows])
        b = np.array([r[2 + 2 * k] for r in rows])
        for i in range(len(rows)):
            ax.plot([a[i], b[i]], [i, i], color=fs.MUTED, lw=2, zorder=1)
        ax.scatter(a, y, s=48, color=fs.MUTED, zorder=2, label="Persistence")
        ax.scatter(b, y, s=56, color=fs.ORANGE, zorder=3, label="Model")
        for i in range(len(rows)):
            ax.text(max(a[i], b[i]) + 0.025, i, f"{b[i]:.2f}", va="center", fontsize=9, color=fs.INK)
        ax.set_xlim(0.2, 1.05)
        ax.set_yticks(y, [LABEL[r[0]] for r in rows] if k == 0 else [""] * len(rows), color=fs.INK)
        ax.grid(axis="y", visible=False)
        ax.set_title(titles[k] + f"\nmean {b.mean():.3f}, persistence {a.mean():.3f}", loc="left",
                     fontsize=10.5, color=fs.INK, pad=10, linespacing=1.45)
        ax.set_xlabel("Proxy score (1 = perfect)")
    axes[1].legend(loc="lower right", bbox_to_anchor=(1.0, 1.22), ncol=2)
    fs.title(fig, "Held-out accuracy, before any public feedback was used",
             "Both forecasts were committed to git before the simulator produced the readings they are scored on.")
    fs.footnote(fig, "Proxy score = 1 / (1 + |error| / σ) vs noisy readings; σ = std over the pilot run "
                     "(the organizer's σ is undisclosed).", y=0.015)
    fs.save(fig, "heldout_scores.png")
    return rows


# ---------------------------------------------------------------- score along the long run
def score_vs_horizon(data):
    curves_m, curves_p = [], []
    for s in fd.SYSTEMS:
        lr = fd.long_run(s, data)
        sg = fd.sigma_proxy(s)
        obs = fd.META[s]["observables"]
        curves_m.append(np.mean([fd.tick_score(lr["pred"][o], lr["y"][o], sg[o]) for o in obs], axis=0))
        curves_p.append(np.mean([fd.tick_score(lr["persist"][o], lr["y"][o], sg[o]) for o in obs], axis=0))
    m, p = np.mean(curves_m, axis=0), np.mean(curves_p, axis=0)
    k = 25
    kern = np.ones(k) / k
    sm = np.convolve(m, kern, mode="valid")
    sp = np.convolve(p, kern, mode="valid")
    tt = np.arange(1, len(m) + 1)[k - 1:]
    fs.apply()
    fig = plt.figure(figsize=(11, 5.6))
    ax = fig.add_axes([0.08, 0.17, 0.89, 0.56])
    sections = json.loads((fs.ROOT / "systems" / "reservoir" / "experiments" / "E103.json").read_text())["sections"]
    names = {"twin_head": "replay of\npilot", "interior_hold": "300-step hold\nat mid-corridor",
             "r_anchor": "rest", "recovery_ladder": "repeated stress,\nvarying recovery",
             "oat_block": "one control\nat a time", "aprbs": "random\nmulti-level"}
    x0 = 0
    for i, sec in enumerate(sections):
        x1 = x0 + sec["length"]
        if i % 2 == 1:
            ax.axvspan(x0, min(x1, 1150), color="#141414", zorder=0, lw=0)
        ax.text((x0 + min(x1, 1150)) / 2, 1.04, names.get(sec["name"], sec["name"]), ha="center", va="bottom",
                fontsize=8.5, color=fs.INK_2, transform=ax.get_xaxis_transform(), linespacing=1.25)
        x0 = x1
    ax.plot(tt, sp, color=fs.MUTED, lw=1.8, label="Persistence (repeat the first reading)")
    ax.plot(tt, sm, color=fs.ORANGE, lw=2, label="Pre-registered L2 v0 forecast")
    ax.set_xlim(0, 1150)
    ax.set_ylim(0.2, 1.0)
    ax.set_xlabel("Steps since reset (open-loop: no readings are fed back)")
    ax.set_ylabel("Proxy score, mean of 10 systems")
    ax.legend(loc="lower left", ncol=2)
    fs.title(fig, "Accuracy depends on the regime more than on the horizon", y=0.975)
    fig.text(0.055, 0.885, "Per-step proxy score along the long run, 25-step moving average. "
             "Shading marks the experiment's sections.", fontsize=10.5, color=fs.INK_2)
    fs.footnote(fig, "Source: E103_pred_L.npz vs E103L readings for all 10 systems. The pilot fit covered "
                     "only the first 280–350 steps of a different run.", y=0.02)
    return fs.save(fig, "score_vs_horizon.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="private copy of data/ (default: $GT_DATA_DIR or ./data)")
    args = ap.parse_args()
    data = fd.data_dir(args.data)
    hero(data)
    print(prereg_forecasts(data))
    rows = heldout_scores(data)
    for r in rows:
        print(f"{r[0]:17s} long run {r[2]:.3f} vs {r[1]:.3f} | continuation ({r[5]} steps) {r[4]:.3f} vs {r[3]:.3f}")
    print(score_vs_horizon(data))


if __name__ == "__main__":
    main()
