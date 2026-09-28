"""R4: realistic discharge CAP (analysis version of hq_dcap_r4). D <= (1 + delta) * C(u) wherever the chain queue >= qmin,
C = s_eff g(dg) (1 + b(dg) ot) the mean capacity law (r4_capmean2_f0.json: refit incl. rising capacity-limited segments), s_eff with an orientation lag on increases (tau_o),
instant on decreases. mbenv already caps D at kappa_hi m(dg) max(s, 5) (1 + ot), 1.4-2x this law. Local D score
(all / late / per run) and bank bite."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(HERE))
import localeval as le  # noqa: E402
import r4_wlittle as wlm  # noqa: E402

CAP2 = json.loads((HERE / "r4_capmean2_f0.json").read_text())
P0 = {"delta": 0.1, "qmin": 60.0, "tau_o": 10.0, "g_knots": CAP2["g_knots"], "g": CAP2["g"], "b": [1.0, CAP2["b"][1]]}


def apply(p, U, q, d):
    cap = (1 + p["delta"]) * wlm.capacity(p, U)
    return np.where(q >= p["qmin"], np.minimum(d, cap), d)


if __name__ == "__main__":
    p = dict(P0)
    for a in sys.argv[1:]:
        k, v = a.split("=", 1)
        p[k] = json.loads(v)
    runs = le.load_runs("hospital_queue")
    sig = le.sigmas(runs)["discharges"]
    base = "models/release/top5/R3/hospital_queue"
    tot = {"all": [0, 0, 0], "late": [0, 0, 0], "le1150": [0, 0, 0]}
    for r in runs:
        pr = le.predict(base, r)
        dn = apply(p, wlm.U_of(r["actions"]), pr["queue"], pr["discharges"])
        Dt = r["y"]["discharges"]
        sb = 1 / (1 + np.abs(pr["discharges"] - Dt) / sig); sn = 1 / (1 + np.abs(dn - Dt) / sig)
        print(f"{r['exp']:5s} changed {int((dn != pr['discharges']).sum()):4d}  D score base {sb.mean():.4f} new {sn.mean():.4f} ({sn.mean() - sb.mean():+.4f})")
        for tag, m in (("all", np.ones(r["T"], bool)), ("late", r["t"] > 1150), ("le1150", r["t"] <= 1150)):
            tot[tag][0] += sb[m].sum(); tot[tag][1] += sn[m].sum(); tot[tag][2] += m.sum()
    for tag, (a_, b_, n) in tot.items():
        print(f"[{tag}] D base {a_ / n:.4f} new {b_ / n:.4f} delta {(b_ - a_) / n:+.5f} (system {(b_ - a_) / n / 3:+.5f})")
