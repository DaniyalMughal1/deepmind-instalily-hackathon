import sys, json, numpy as np
from scipy.optimize import least_squares
exec(open("public_top5/analysis/wildlife/r7_wl_food_core.py").read().split("early = lambda")[0])
early = lambda r: (r["t"] <= 1150)
late = lambda r: (r["t"] > 1150) & (np.array([r["exp"] == "E103L"] * r["T"]))
def since(k):
    q = CT[k][0]; out = np.full(len(q), 10**6); last = None
    for i in range(len(q)):
        if q[i] >= 5: last = i
        out[i] = (i - last) if last is not None else 10**6
    return out
SN = [since(k) for k in range(len(runs))]
mode = sys.argv[1]
names = ["r", "theta", "M", "a", "b", "thx", "sw", "m"]
LO = np.array([0.06, 0.4, 0.1, 0.005, 0.02, 20.0, 0.02, 2.0]); HI = np.array([0.35, 2.0, 0.9, 0.3, 3.0, 45.0, 0.5, 12.0])
def resid(o, th, sel):
    out = []
    for k, r in enumerate(runs):
        q, h, c = CT[k]
        y = food(o, list(th), q, h, c, chain[k][o])
        m = np.isfinite(r["y"][o]) & sel(r) & (q < 5) & (SN[k] <= 120)
        out.append((y - r["y"][o])[m] / sig[o])
    return np.concatenate(out)
res = {}
for o in ["prey_north", "prey_south"]:
    sel = early if mode == "early" else (lambda r: np.ones(r["T"], bool))
    best = None
    for st in [[0.14, 1.0, 0.45, 0.05, 0.5, 32, 0.1, 4], [0.14, 0.6, 0.5, 0.03, 1.0, 35, 0.05, 6], [0.2, 1.0, 0.4, 0.1, 0.3, 28, 0.2, 3]]:
        rr = least_squares(lambda th: resid(o, th, sel), st, bounds=(LO, HI), loss="soft_l1", f_scale=0.3, diff_step=1e-3, max_nfev=400)
        if best is None or rr.cost < best.cost: best = rr
    th = list(best.x)
    ch = lambda s: float(np.mean(np.concatenate([(1 / (1 + np.abs(chain[k][o] - r["y"][o]) / sig[o]))[np.isfinite(r["y"][o]) & s(r)] for k, r in enumerate(runs)])))
    allm = lambda r: np.ones(r["T"], bool)
    print(o, dict(zip(names, np.round(th, 4).tolist())))
    print("  all: chain %.4f -> %.4f  early %.4f -> %.4f  late: %.4f -> %.4f" % (ch(allm), score(o, th), ch(early), score(o, th, early), ch(late), score(o, th, late)))
    res[o] = th
json.dump(res, open(sys.argv[2], "w"))
