"""Shared look for every README figure: black card, off-white ink, one orange accent.

The palette follows the event's own print: black, off-white and the orange from the
Toronto '26 shirt. Orange marks the forecaster (or the final result); warm gray marks
context (baseline, observations, earlier stages).
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "figures"

BG = "#0B0B0B"        # card surface
INK = "#EDE9E3"       # primary text, observed data
INK_2 = "#A8A39B"     # secondary text
MUTED = "#6F6A63"     # baselines, context marks
GRID = "#242424"      # hairline grid
ORANGE = "#FF7C27"    # forecaster / final result (sampled from the event shirt)
ORANGE_RAMP = ["#6E3B1C", "#9C4C1D", "#CC6220", "#FF7C27"]  # ordinal: earlier -> later stages


def _load_fonts() -> str:
    for p in (Path.home() / "Library/Fonts/Inter.ttc", Path("/Library/Fonts/Inter.ttc"),
              Path("/usr/share/fonts/truetype/inter/Inter.ttc")):
        if p.is_file():
            font_manager.fontManager.addfont(str(p))
            return "Inter"
    return "DejaVu Sans"


FONT = _load_fonts()


def apply() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
        "font.family": FONT, "font.size": 11,
        "text.color": INK, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.edgecolor": GRID, "axes.linewidth": 0.8,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.major.size": 0, "ytick.major.size": 0, "xtick.major.pad": 6, "ytick.major.pad": 6,
        "legend.frameon": False, "legend.fontsize": 10, "legend.labelcolor": INK_2,
        "lines.solid_capstyle": "round", "lines.dash_capstyle": "round",
    })


def title(fig, text: str, sub: str | None = None, x: float = 0.055, y: float = 0.95) -> None:
    fig.text(x, y, text, fontsize=16, fontweight="semibold", color=INK, ha="left", va="top")
    if sub:
        fig.text(x, y - 0.065, sub, fontsize=10.5, color=INK_2, ha="left", va="top")


def footnote(fig, text: str, x: float = 0.055, y: float = 0.03) -> None:
    fig.text(x, y, text, fontsize=8.5, color=MUTED, ha="left", va="bottom")


def save(fig, name: str, dpi: int = 200) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    fig.savefig(path, dpi=dpi, facecolor=BG)
    plt.close(fig)
    return path
