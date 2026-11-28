"""Regenerate the README's leaderboard figures from the submission ledger.

    python scripts/make_figures.py

Inputs (all in this repository):
  subs/ledger.jsonl          every build, upload and public score, as recorded during the event
  public_top5/state.json     the best public folder per system (the "public-max" registry)

Outputs: assets/figures/{score_by_system,score_progression,gain_by_stage}.png

Only public development-leaderboard scores exist here. Final (private) scores were never
written to the repository, so no figure claims them.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

import figstyle as fs

LEDGER = fs.ROOT / "subs" / "ledger.jsonl"
STATE = fs.ROOT / "public_top5" / "state.json"

LABEL = {
    "ad_auction": "Ad auction", "epidemic": "Epidemic", "hospital_queue": "Hospital queue",
    "market": "Market", "power_grid": "Power grid", "reservoir": "Reservoir",
    "social_contagion": "Social contagion", "supply_chain": "Supply chain",
    "traffic": "Traffic", "wildlife": "Wildlife",
}
SYSTEMS = sorted(LABEL)

# Which modelling stage each scored ZIP belongs to, keyed by the ledger's "source" folder.
STAGES = [
    ("Persistence baseline", lambda src: src is None),
    ("Ridge filter bank (L2)", lambda src: src in ("models/release/l2v0", "models/release/l2v1")),
    ("Modal state-space (L1)", lambda src: src == "models/release/l1v0"),
    ("Mechanistic layers", lambda src: src.startswith("models/release/st") or src.endswith("best_public")),
    ("Targeted refinements", lambda src: src.startswith("models/release/top5")),
]


def load():
    events = [json.loads(line) for line in LEDGER.read_text().splitlines() if line.strip()]
    built = {e["zip"]: e for e in events if e["event"] == "built"}
    uploaded = {e["zip"]: e for e in events if e["event"] == "uploaded"}
    order, scores = [], {}
    for e in events:
        if e["event"] != "scored":
            continue
        if e["zip"] not in scores:
            order.append(e["zip"])
            scores[e["zip"]] = {}
        scores[e["zip"]][e["system"]] = e["score"]
    return order, scores, built, uploaded


def stage_of(src):
    for i, (_, test) in enumerate(STAGES):
        if test(src):
            return i
    raise ValueError(src)


def progression():
    """Best public score so far per system after each scored upload, in upload order."""
    order, scores, built, uploaded = load()
    best, rows = {}, []
    for z in order:
        for s, v in scores[z].items():
            best[s] = max(best.get(s, 0.0), v)
        ts = datetime.fromisoformat(uploaded.get(z, {}).get("ts") or built[z]["ts"])
        rows.append({"zip": z, "ts": ts, "stage": stage_of(built[z].get("source")),
                     "best": dict(best), "mean": sum(best.get(s, 0.0) for s in SYSTEMS) / len(SYSTEMS)})
    return rows


def baseline_and_final():
    order, scores, _, _ = load()
    base = scores[order[0]]                       # PUBLIC_0923_1253: persistence for all 10
    state = json.loads(STATE.read_text())
    final = {s: state["systems"][s]["score"] for s in SYSTEMS}
    assert abs(sum(final.values()) / 10 - state["mean"]) < 5e-5
    return base, final


# ---------------------------------------------------------------- figure 1: per-system dumbbell
def fig_score_by_system():
    base, final = baseline_and_final()
    systems = sorted(SYSTEMS, key=lambda s: final[s])
    fs.apply()
    fig = plt.figure(figsize=(10, 6.6))
    ax = fig.add_axes([0.2, 0.15, 0.7, 0.63])
    y = np.arange(len(systems))
    for i, s in enumerate(systems):
        ax.plot([base[s], final[s]], [i, i], color=fs.MUTED, lw=2, zorder=1)
    ax.scatter([base[s] for s in systems], y, s=60, color=fs.MUTED, zorder=2, label="Persistence baseline")
    ax.scatter([final[s] for s in systems], y, s=70, color=fs.ORANGE, zorder=3, label="Best submitted forecaster")
    for i, s in enumerate(systems):
        ax.text(final[s] + 0.018, i, f"{final[s]:.3f}", va="center", fontsize=10, color=fs.INK)
        ax.text(base[s] - 0.018, i, f"{base[s]:.3f}", va="center", ha="right", fontsize=9, color=fs.INK_2)
    ax.set_yticks(y, [LABEL[s] for s in systems], fontsize=11, color=fs.INK)
    ax.set_xlim(0.0, 1.0)
    ax.set_xticks(np.linspace(0, 1, 6))
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Public leaderboard score (1.0 = perfect forecast)")
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, handletextpad=0.3, columnspacing=1.6)
    mb, mf = np.mean(list(base.values())), np.mean(list(final.values()))
    fs.title(fig, "Every system improved; the lowest baselines gained the most",
             f"Mean across 10 systems: {mb:.3f} → {mf:.3f}  (+{mf - mb:.3f} absolute, "
             f"+{(mf / mb - 1) * 100:.0f}% relative)")
    fs.footnote(fig, "Source: subs/ledger.jsonl, public_top5/state.json. Public development leaderboard; "
                     "per tick 1 / (1 + |error| / σ), over 40 hidden 4,000-step episodes.")
    return fs.save(fig, "score_by_system.png")


# ---------------------------------------------------------------- figure 2: progression over the week
def fig_score_progression():
    rows = progression()
    fs.apply()
    fig = plt.figure(figsize=(10, 5.6))
    ax = fig.add_axes([0.08, 0.14, 0.88, 0.62])
    t = [r["ts"] for r in rows]
    m = [r["mean"] for r in rows]
    ax.step(t, m, where="post", color=fs.ORANGE, lw=2, zorder=3)
    ax.scatter(t, m, s=16, color=fs.ORANGE, zorder=4)
    # label the first upload that reached each stage's best value
    for k, (name, _) in enumerate(STAGES):
        idx = [i for i, r in enumerate(rows) if r["stage"] == k]
        if not idx:
            continue
        j = max(idx, key=lambda i: rows[i]["mean"])
        dy = -0.06 if k in (1, 3) else 0.035
        dx = {1: 9, 0: 4}.get(k, 0)
        ax.annotate(f"{name}\n{rows[j]['mean']:.3f}", (t[j], m[j]), xytext=(t[j] + timedelta(hours=dx), m[j] + dy),
                    fontsize=9, color=fs.INK, ha="center", va="bottom" if dy > 0 else "top",
                    arrowprops=dict(arrowstyle="-", color=fs.MUTED, lw=0.8))
    ax.set_ylim(0.25, 0.85)
    ax.set_ylabel("Mean public score, best so far")
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.set_xlim(t[0].replace(hour=0, minute=0), t[-1].replace(hour=23, minute=59))
    fs.title(fig, "Six days of public uploads, 0.342 → 0.772",
             f"Each step is one scored upload ({len(rows)} in total). "
             "Earlier stages are kept as the base that later stages build on.")
    fs.footnote(fig, "Source: subs/ledger.jsonl. Mean over all 10 systems of the best public score reached "
                     "so far by each system. Times are America/Toronto.")
    return fs.save(fig, "score_progression.png")


# ---------------------------------------------------------------- figure 3: where the gain came from
def fig_gain_by_stage():
    rows = progression()
    base, final = baseline_and_final()
    end_of_stage = {}
    for r in rows:
        end_of_stage[r["stage"]] = r["best"]
    gains = {s: [] for s in SYSTEMS}
    prev = {s: base[s] for s in SYSTEMS}
    for k in range(1, len(STAGES)):
        cur = end_of_stage.get(k, prev)
        for s in SYSTEMS:
            gains[s].append(cur.get(s, prev[s]) - prev[s])
        prev = {s: cur.get(s, prev[s]) for s in SYSTEMS}
    for s in SYSTEMS:
        assert abs(prev[s] - final[s]) < 1e-9, (s, prev[s], final[s])
    systems = sorted(SYSTEMS, key=lambda s: final[s] - base[s])
    fs.apply()
    fig = plt.figure(figsize=(10, 6.6))
    ax = fig.add_axes([0.2, 0.17, 0.74, 0.6])
    y = np.arange(len(systems))
    left = np.zeros(len(systems))
    for k in range(len(STAGES) - 1):
        w = np.array([gains[s][k] for s in systems])
        ax.barh(y, w, left=left, height=0.62, color=fs.ORANGE_RAMP[k], edgecolor=fs.BG, linewidth=1.5,
                label=STAGES[k + 1][0])
        left += w
    for i, s in enumerate(systems):
        ax.text(left[i] + 0.01, i, f"+{left[i]:.3f}", va="center", fontsize=10, color=fs.INK)
    ax.set_yticks(y, [LABEL[s] for s in systems], fontsize=11, color=fs.INK)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 0.66)
    ax.set_xlabel("Gain in public score over persistence")
    ax.legend(loc="upper center", bbox_to_anchor=(0.42, -0.1), ncol=4, handlelength=1.2, columnspacing=1.4)
    fs.title(fig, "Where the improvement came from",
             "Gain added by each modelling stage, per system (best public score at the end of the stage).")
    fs.footnote(fig, "Source: subs/ledger.jsonl and public_top5/state.json. Stages in order of submission; "
                     "a stage that was not uploaded for a system adds zero.")
    return fs.save(fig, "gain_by_stage.png")


if __name__ == "__main__":
    for f in (fig_score_by_system, fig_score_progression, fig_gain_by_stage):
        print(f())
