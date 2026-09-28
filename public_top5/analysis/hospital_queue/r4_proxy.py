"""R4: physics PROXY truth on test-like schedules (model disagreement only; NOT accuracy). A mean mass-balance queue
built from the same local identities the candidates use, so it states what each candidate is worth IF the physics
holds off-support (an upper-side magnitude, not an estimate):
  C  = s_eff g(dg) (1 + b(dg) ot)  (r4_capmean2_f0.json; s_eff instant down, tau 10 up)
  N  = 11.48 - loss_mean(Q) + el * phi_mean(Q)          (local stock-flow means)
  D  = min(C, Q + N - FL);  Q' = min(Q + N - D, Lcap(dg))   (Lcap = dglevel L(dg) at dg < 0.4, else 330)
  W  = 0.92 W + 0.08 * 1.2 (Q - FL) / max(EMA_30(D), 0.3)   (Little with lagged throughput; local teacher fit)
Scores the R3 base and each cand4 candidate against it with local sigmas, per category and per observable."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(HERE))
import localeval as le  # noqa: E402
import r4_exposure as ex  # noqa: E402

FL = 22.66386785888851
CAP = json.loads((HERE / "r4_capmean2_f0.json").read_text())
LQ = [0, 60, 90, 120, 150, 180, 210, 240, 270, 290, 305, 315, 325, 340]
LV = [0.0, 0.04, 0.11, 0.31, 0.82, 1.28, 1.68, 2.26, 2.77, 3.14, 3.22, 3.39, 6.25, 10.46]
PQ = [0, 150, 165, 195, 225, 280, 300]
PV = [1.0, 1.0, 0.85, 0.35, 0.15, 0.04, 0.0]
SIG = {"wait_time": 26.660067518719515, "queue": 101.22284839836898, "discharges": 4.507706}


def proxy(U, init):
    n = len(U)
    s, el, dg, ot = U[:, 0], U[:, 1], U[:, 2], U[:, 4]
    se = np.empty(n); x = 20.0
    for i in range(n):
        x = s[i] if s[i] < x else x + (s[i] - x) / 10.0
        se[i] = x
    C = se * np.interp(dg, CAP["g_knots"], CAP["g"]) * (1 + np.interp(dg, [0.4, 0.75], CAP["b"]) * ot)
    Lc = np.where(dg < 0.4, np.interp(dg, [0.1, 0.25, 0.4], [158.6, 207.25, 309.86]), 330.0)
    q, w, e = float(init["queue"]), float(init["wait_time"]), 11.5
    Q, D, W = np.empty(n), np.empty(n), np.empty(n)
    for t in range(n):
        N = 11.48 - np.interp(q, LQ, LV) + el[t] * np.interp(q, PQ, PV)
        d = min(C[t], max(q + N - FL, 0.0))
        q = min(q + N - d, Lc[t]) if q + N - d > Lc[t] else q + N - d
        q = max(q, FL)
        e += (d - e) / 30.0
        w = 0.92 * w + 0.08 * 1.2 * max(q - FL, 0.0) / max(e, 0.3)
        Q[t], D[t], W[t] = q, d, w
    return {"queue": Q, "discharges": D, "wait_time": W}


if __name__ == "__main__":
    n_per = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    cands = sys.argv[2:] or ["r4_s5ext", "r4_fillenv", "r4_dcap"]
    folders = {"base": "models/release/top5/R3/hospital_queue", **{c: f"models/release/top5/cand4/hospital_queue/{c}" for c in cands}}
    mods = {k: le.load(v) for k, v in folders.items()}
    acc = {}
    for kind, init, acts in ex.bank_all(n_per):
        U = np.array([[a[c] for c in ex.mimic.CTRL] for a in acts])
        tr = proxy(U, init)
        for k, m in mods.items():
            p = m.predict(dict(init), list(acts), {})
            for o in SIG:
                y = np.array([r[o] for r in p])
                sc = float(np.mean(1 / (1 + np.abs(y - tr[o]) / SIG[o])))
                acc.setdefault(k, {}).setdefault(kind, {}).setdefault(o, []).append(sc)
    kinds = sorted(next(iter(acc.values())))
    for k in acc:
        row = {kind: {o: round(float(np.mean(acc[k][kind][o])), 4) for o in SIG} for kind in kinds}
        tot = {o: float(np.mean([np.mean(acc[k][kind][o]) for kind in kinds])) for o in SIG}
        if k == "base":
            base_tot, base_row = tot, row
            print("base vs proxy", {o: round(v, 4) for o, v in tot.items()}, "mean", round(float(np.mean(list(tot.values()))), 4))
        else:
            d = {o: round(tot[o] - base_tot[o], 5) for o in SIG}
            dk = {kind: round(float(np.mean([row[kind][o] - base_row[kind][o] for o in SIG])), 5) for kind in kinds}
            print(k, "delta vs base (proxy)", d, "system", round(float(np.mean(list(d.values()))), 5), "by kind", dk)
