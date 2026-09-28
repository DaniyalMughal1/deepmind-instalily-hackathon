"""R4: regime exposure of the R3 base on test-like schedules (model-only). Two banks: the shadow-lab category mimic
(mimic.bank) and the production build/_runner.schedule. Caches base outputs in r4_bank_<n>.npz (session scratchpad)."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
sys.path.insert(0, str(ROOT / "build"))
sys.path.insert(0, str(HERE))
import localeval as le  # noqa: E402
import mimic  # noqa: E402
from _runner import schedule  # noqa: E402

BASE = "models/release/top5/R3/hospital_queue"
N_PER = int(sys.argv[1]) if len(sys.argv) > 1 else 10
FL = 22.66386785888851
SCRATCH = Path("/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad")


def bank_all(n_per):
    out = [(k, i, a) for k, i, a in mimic.bank(n_per)]
    rng = np.random.default_rng(99)
    for j in range(n_per * 2):
        init = {"wait_time": float(rng.uniform(2, 5)), "queue": float(rng.uniform(30, 70)), "discharges": float(rng.uniform(8, 15))}
        out.append(("runner", init, schedule(mimic.META, 4000, rng)))
    return out


def since_change(U):
    sc = np.zeros(len(U), int)
    for t in range(1, len(U)):
        sc[t] = 0 if np.any(U[t] != U[t - 1]) else sc[t - 1] + 1
    return sc


def build(n_per):
    cache = SCRATCH / f"r4_bank_{n_per}.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        return {k: z[k] for k in z.files}
    mod = le.load(BASE)
    K, Us, Q, D, W, SC, EP = [], [], [], [], [], [], []
    for e, (kind, init, acts) in enumerate(bank_all(n_per)):
        p = mod.predict(dict(init), list(acts), {})
        U = mimic.U_of(acts)
        K += [kind] * len(acts); Us.append(U); SC.append(since_change(U)); EP.append(np.full(len(acts), e))
        Q.append([x["queue"] for x in p]); D.append([x["discharges"] for x in p]); W.append([x["wait_time"] for x in p])
    out = {"kind": np.array(K), "U": np.vstack(Us), "Q": np.concatenate(Q), "D": np.concatenate(D), "W": np.concatenate(W),
           "sc": np.concatenate(SC), "ep": np.concatenate(EP)}
    np.savez(cache, **out)
    return out


if __name__ == "__main__":
    B = build(N_PER)
    U, Q, D, W, sc, K = B["U"], B["Q"], B["D"], B["W"], B["sc"], B["kind"]
    s, el, dg, up, ot, fu = U.T
    rep = {}
    for kind in ("sustained", "order", "recovery", "composition", "runner", "all"):
        m = np.ones(len(K), bool) if kind == "all" else K == kind
        sat = m & (Q > 250)
        rep[kind] = {
            "n": int(m.sum()),
            "s<5": round(float((m & (s < 5)).mean() / m.mean()), 3),
            "s<3": round(float((m & (s < 3)).mean() / m.mean()), 3),
            "sat(Q>250)": round(float(sat.sum() / m.sum()), 3),
            "sat & D<1": round(float((sat & (D < 1)).sum() / m.sum()), 3),
            "sat & el>=10 & s>=8": round(float((sat & (el >= 10) & (s >= 8)).sum() / m.sum()), 3),
            "dg<0.4": round(float((m & (dg < 0.4)).sum() / m.sum()), 3),
            "W>100": round(float((m & (W > 100)).sum() / m.sum()), 3),
            "Q<30": round(float((m & (Q < 30)).sum() / m.sum()), 3),
            "is_r": round(float((m & (np.abs(s - 20) < 1e-9) & (el == 0) & (np.abs(dg - 0.4) < 1e-9)).sum() / m.sum()), 3),
            "W_med_sat": round(float(np.median(W[sat])) if sat.any() else 0, 1),
            "D_med_sat": round(float(np.median(D[sat])) if sat.any() else 0, 2),
        }
    sys.stdout.write(json.dumps(rep, indent=1) + "\n")
