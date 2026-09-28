import sys, os, json, numpy as np
REF_ONLY = os.environ.get('WL_FOOD_REF_ONLY', '1') == '1'
from scipy.optimize import minimize
sys.path.insert(0, "public_top5/tools")
import localeval as L
runs = L.load_runs("wildlife"); sig = L.sigmas(runs)
BASE = "models/release/top5/R5/wildlife"
M = json.load(open(BASE + "/model.json"))
G = M["structure"][2]
chain = [L.predict(BASE, r) for r in runs]
def ctr(r):
    q = np.array([a["hunting_quota"] for a in r["actions"]]); h = np.array([a["habitat_protection"] for a in r["actions"]]); c = np.array([a["corridor_access"] for a in r["actions"]])
    return q, h, c
CT = [ctr(r) for r in runs]

def food(o, th, q, h, c, yc):
    r_, tht, Mx, a, b, thx, sw, mm = th
    p = G["params"][o]; K = G["K"][o]
    n = len(q); y = yc.copy(); S = 0.0; x = None
    for i in range(n):
        if (q[i] <= 0.5 and h[i] >= 0.9 and c[i] <= 0.1) if REF_ONLY else (q[i] < 5.0) and S > 1e-4:
            if x is None:
                x = y[i - 1] if i > 0 else yc[0]
            ke = K * (1 - p["kh"] * (1 - h[i]))
            kf = ke * (1 + Mx * S)
            xr = max(x, 0.0) / kf
            x = max(p["fl"], x + r_ * x * (1 - xr ** tht) - min(q[i], p["e"] * x) - p["dh"] * (1 - h[i]) * x - p["dc"] * c[i] * x)
            w = min(1.0, S / sw)
            y[i] = yc[i] + w * (x - yc[i])
        else:
            x = None
        pi = y[i]
        ramp = min(max((thx - pi) / 10.0, 0.0), 1.0)
        S = S + a * (1 - S) * ramp - b * S * (max(pi, 0.0) / K) ** mm
        S = min(max(S, 0.0), 1.0)
    return y

def score(o, th, sel=None):
    tot = []; 
    for k, r in enumerate(runs):
        q, h, c = CT[k]
        y = food(o, th, q, h, c, chain[k][o])
        s = 1 / (1 + np.abs(y - r["y"][o]) / sig[o])
        m = np.isfinite(r["y"][o])
        if sel is not None: m &= sel(r)
        tot.append(s[m])
    return float(np.mean(np.concatenate(tot)))

early = lambda r: (r["t"] <= 1150)
late = lambda r: (r["t"] > 1150) & (np.array([r["exp"] == "E103L"] * r["T"]))
x0 = {"prey_north": [0.14, 0.7, 0.5, 0.05, 0.5, 35.0, 0.3, 4.0], "prey_south": [0.14, 0.7, 0.55, 0.05, 0.5, 35.0, 0.3, 4.0]}
LO = [0.03, 0.2, 0.0, 0.001, 0.01, 10.0, 0.02, 1.0]; HI = [0.6, 3.0, 1.5, 0.5, 3.0, 60.0, 1.0, 12.0]
res = {}
for o in ["prey_north", "prey_south"]:
    
    fit_sel = early if (len(sys.argv) > 1 and sys.argv[1] == "early") else None
    f = lambda th: -score(o, list(np.clip(th, LO, HI)), fit_sel)
    best = None
    for st in [x0[o], [0.14, 0.5, 0.6, 0.08, 1.0, 40, 0.2, 6.0], [0.12, 1.0, 0.4, 0.03, 0.3, 30, 0.5, 3.0], [0.2, 0.6, 0.5, 0.05, 2.0, 35, 0.1, 8.0]]:
        rr = minimize(f, st, method="Powell", bounds=list(zip(LO, HI)), options={"maxiter": 4000, "xtol": 1e-3, "ftol": 1e-7})
        if best is None or rr.fun < best.fun: best = rr
    th = list(np.clip(best.x, LO, HI))
    chain_all = float(np.mean(np.concatenate([(1 / (1 + np.abs(chain[k][o] - r["y"][o]) / sig[o]))[np.isfinite(r["y"][o])] for k, r in enumerate(runs)])))
    chain_late = float(np.mean(np.concatenate([(1 / (1 + np.abs(chain[k][o] - r["y"][o]) / sig[o]))[np.isfinite(r["y"][o]) & late(r)] for k, r in enumerate(runs)])))
    print(o, "th", np.round(th, 4).tolist())
    print("  all: chain %.4f -> %.4f   early(fit) -> %.4f   late: chain %.4f -> %.4f" % (chain_all, score(o, th), score(o, th, early), chain_late, score(o, th, late)))
    res[o] = th
json.dump(res, open(sys.argv[2] if len(sys.argv) > 2 else "/dev/null", "w"))
