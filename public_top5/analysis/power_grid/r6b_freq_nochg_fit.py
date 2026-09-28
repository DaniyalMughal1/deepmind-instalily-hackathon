"""R6 power_grid (lane r6b): frequency law WITHOUT the charging-allowance input.

Motivation: R5's frequency (0.5 * st2 + 0.5 * pg_freq_ll fullL) carries a quadratic charging hump (+0.3 to +0.37 Hz at
charging 0.5 vs 0 or 1, fitted to the single charging-0.5 segment t 121-420 that is also the only price 0.75 / dispatch
75 / ic 0.6 hold). The clean local A/B (E102A vs E102B, t 31-45, charging 0 vs 1, all else equal) shows no charging
effect on any observable (freq 49.591 vs 49.594), and E103L t 817-831 (charging 0 alone) shows no step. On test-like
schedules the hump moves frequency by 0.098 Hz mean |delta| (57% of rows) - large exposure.
Fits frequency-only modal OE laws (r5_freq_loadlaw_fit.fit) on t <= 1150 with input subsets, scores in / W1 / W2 /
short vs the fair OOS R5-like blend (0.5 * st2 [R3 folder freq, trained t <= 1150] + 0.5 * fullL fit on t <= 1150).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/power_grid/r6b_freq_nochg_fit.py [variants]
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import r5_freq_loadlaw_fit as G  # noqa: E402

F, le, runs, sf = G.F, G.le, G.runs, G.sf
G.VAR["diL"] = ([1, 3, 5, 7], True)
G.VAR["pdiL"] = ([0, 1, 3, 4, 5, 7], True)
R3 = "models/release/top5/R3/power_grid"
if __name__ == "__main__":
    variants = sys.argv[1].split(",") if len(sys.argv) > 1 else ["pdiL", "diL"]
    fl = F.fit(runs, 1150, F.COLS["pd"])
    st2 = {r["run_id"]: le.predict(R3, r)["frequency"] for r in runs}
    fmf = G.fit(runs, 1150, *G.VAR["fullL"], fl)
    ref = {r["run_id"]: 0.5 * st2[r["run_id"]] + 0.5 * G.predict(fmf, fl, r["actions"]) for r in runs}
    sels = {"in": lambda r: r["t"] <= 1150, "W1": lambda r: (r["t"] > 1150) & (r["t"] <= 1325), "W2": lambda r: r["t"] > 1325,
            "short": lambda r: np.full(r["T"], r["exp"] != "E103L")}
    for v in variants:
        fm = G.fit(runs, 1150, *G.VAR[v], fl)
        pv = {r["run_id"]: G.predict(fm, fl, r["actions"]) for r in runs}
        for w in (0.5, 1.0):
            line = f"{v} w{w}"
            for tag, s in sels.items():
                a, b = [], []
                for r in runs:
                    m = s(r) & ~np.isnan(r["y"]["frequency"])
                    if not m.any():
                        continue
                    y = r["y"]["frequency"][m]
                    a.append(1 / (1 + np.abs(ref[r["run_id"]][m] - y) / sf))
                    p = (1 - w) * st2[r["run_id"]] + w * pv[r["run_id"]]
                    b.append(1 / (1 + np.abs(p[m] - y) / sf))
                line += f" | {tag} R5like {np.mean(np.concatenate(a)):.4f} cand {np.mean(np.concatenate(b)):.4f}"
            print(line, flush=True)
