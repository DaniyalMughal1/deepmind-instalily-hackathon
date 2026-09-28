"""R4: saturated service-capacity law for discharges, fitted on local rows with plenty of work (true Q > QMIN).
C = s_eff * g(dg) * (1 + b(dg) * ot);  g piecewise linear on DG_KNOTS;  b(dg) = b0 at dg <= 0.4 -> b1 at dg >= 0.75.
s_eff = staffing with an orientation lag on increases (first-order, tau_o), instant on decreases.
Fits by maximising the local D score (sigma 4.5077) on the selected rows; prints per-segment truth / base / law means
and scores, plus a fit that EXCLUDES t > 1150 (late rows) to check s / ot parts out of sample."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import localeval as le  # noqa: E402

BASE = "models/release/top5/R3/hospital_queue"
C = ["staffing", "elective_scheduling", "diagnostic_allocation", "urgent_priority", "overtime", "followup_capacity"]
DG_KNOTS = [0.1, 0.25, 0.4, 0.575, 0.75, 0.8]
QMIN = 60.0
runs = le.load_runs("hospital_queue")
SIG = le.sigmas(runs)["discharges"]


def s_eff(s, tau_o, s0=None):
    out = np.empty(len(s))
    x = s[0] if s0 is None else s0
    for i, v in enumerate(s):
        x = v if v < x else x + (v - x) / tau_o
        out[i] = x
    return out


def law(par, U, tau_o=None):
    g = np.interp(U[:, 2], DG_KNOTS, par["g"])
    b = np.interp(U[:, 2], [0.4, 0.75], [par["b0"], par["b1"]])
    se = s_eff(U[:, 0], par.get("tau_o", 8.0) if tau_o is None else tau_o, 20.0)
    return se * g * (1 + b * U[:, 4])


def rows(sel_late=None):
    out = []
    for r in runs:
        U = np.array([[a[c] for c in C] for a in r["actions"]])
        sc = np.zeros(len(U), int)
        for t in range(1, len(U)):
            sc[t] = 0 if np.any(U[t] != U[t - 1]) else sc[t - 1] + 1
        Qp = np.r_[r["initial"]["queue"], r["y"]["queue"][:-1]]
        m = (Qp > QMIN) & (r["y"]["queue"] > QMIN) & (r["t"] > 3)
        if sel_late == "exclude":
            m &= r["t"] <= 1150
        elif sel_late == "only":
            m &= r["t"] > 1150
        out.append((r, U, m, sc))
    return out


def unpack(x):
    return {"g": list(np.abs(x[:6])), "b0": float(x[6]), "b1": float(x[7]), "tau_o": float(np.exp(x[8]))}


def objective(x, R):
    par = unpack(x)
    tot, n = 0.0, 0
    for r, U, m, sc in R:
        if not m.any():
            continue
        c = law(par, U)
        e = np.abs(c[m] - r["y"]["discharges"][m])
        tot += np.sum(1 / (1 + e / SIG)); n += m.sum()
    return -tot / n


def fit(R):
    x0 = np.array([0.45, 0.58, 0.51, 0.44, 0.36, 0.34, 1.0, 0.25, np.log(8.0)])
    best = None
    for start in (x0, x0 * np.r_[np.ones(8) * 1.1, 1.0], x0 * np.r_[np.ones(8) * 0.9, 1.0]):
        res = minimize(objective, start, args=(R,), method="Nelder-Mead", options={"maxiter": 6000, "xatol": 1e-4, "fatol": 1e-7})
        if best is None or res.fun < best.fun:
            best = res
    return unpack(best.x), -best.fun


def report(par, R, tag):
    P = {r["run_id"]: le.predict(BASE, r) for r, *_ in R}
    tb, tl, n = 0.0, 0.0, 0
    for r, U, m, sc in R:
        if not m.any():
            continue
        c = law(par, U)
        d, pb = r["y"]["discharges"], P[r["run_id"]]["discharges"]
        tb += np.sum(1 / (1 + np.abs(pb[m] - d[m]) / SIG)); tl += np.sum(1 / (1 + np.abs(c[m] - d[m]) / SIG)); n += m.sum()
    print(f"[{tag}] rows {n}  base {tb / n:.4f}  law {tl / n:.4f}")


if __name__ == "__main__":
    R_all = rows()
    par, sc_ = fit(R_all)
    print("fit ALL:", json.dumps({k: (np.round(v, 3).tolist() if isinstance(v, list) else round(v, 3)) for k, v in par.items()}), round(sc_, 4))
    report(par, R_all, "all rows, fit all (in-sample)")
    report(par, rows("only"), "late rows, fit all")
    R_ex = rows("exclude")
    par2, _ = fit(R_ex)
    print("fit t<=1150:", json.dumps({k: (np.round(v, 3).tolist() if isinstance(v, list) else round(v, 3)) for k, v in par2.items()}))
    report(par2, rows("only"), "late rows, fit t<=1150 (g at dg<0.4 unidentified)")
    # per segment table (fit all)
    for r, U, m, sc in R_all:
        c = law(par, U)
        pb = le.predict(BASE, r)["discharges"]
        s = 0
        for t in range(1, r["T"] + 1):
            if t == r["T"] or np.any(U[t] != U[s]):
                mm = m.copy(); mm[:s] = False; mm[t:] = False
                if mm.sum() >= 8:
                    d = r["y"]["discharges"]
                    f = lambda y: np.mean(1 / (1 + np.abs(y[mm] - d[mm]) / SIG))  # noqa: E731
                    print(f"  {r['exp']:5s} t{s+1:5d}-{t:5d} u={np.round(U[s],2).tolist()} n={mm.sum():3d} D {d[mm].mean():5.2f} base {pb[mm].mean():5.2f} law {c[mm].mean():5.2f} | score base {f(pb):.3f} law {f(c):.3f}")
                s = t
