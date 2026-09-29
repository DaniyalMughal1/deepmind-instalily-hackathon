import json, sys, time
from pathlib import Path
import numpy as np
ROOT = Path("<repo>")
sys.path.insert(0, str(ROOT / "public_top5/tools"))
import localeval as le, pubsched
B = "models/release/top5/R8/supply_chain"
C = "models/release/top5/candW/supply_chain/"
F = {"A": C + "w1_retload_j60", "B_onA": C + "w2_retloadJ_onA", "B_alone": C + "w2_retloadJ_alone"}
runs = le.load_runs("supply_chain"); sig = le.sigmas(runs)
def loc(f, ref):
    d = n = dl = nl = 0.0
    for r in runs:
        p0 = le.predict(ref, r); p1 = le.predict(f, r)
        for o in sig:
            y = r["y"][o]; ok = ~np.isnan(y)
            s0 = 1/(1+np.abs(p0[o]-y)/sig[o]); s1 = 1/(1+np.abs(p1[o]-y)/sig[o])
            d += (s1-s0)[ok].sum()/3; dl += (s1-s0)[ok & (r["t"] > 1150)].sum()/3
        n += (~np.isnan(r["y"]["inventory_retail"])).sum(); nl += ((~np.isnan(r["y"]["inventory_retail"])) & (r["t"] > 1150)).sum()
    return round(d/n, 5), round(dl/nl, 5)
for k, f in F.items():
    print(k, "vs R8 local all/late", loc(f, B))
print("B_onA vs A", loc(F["B_onA"], F["A"]))
meta = json.loads((ROOT / "static/kit_meta.json").read_text())["supply_chain"]
census = json.loads((ROOT / "static/census_summary.json").read_text())["supply_chain"]["stats"]
obs = meta["observables"]
mods = {k: le.load(f) for k, f in list(F.items()) + [("R8", B)]}
rng = np.random.default_rng(1234)
ch = {k: [] for k in F}; dm = {k: [] for k in F}; rt = {k: [] for k in F}; bycat = {k: {} for k in F}
for e in range(40):
    kind = ["sustained", "order", "recovery", "composition"][e % 4]
    acts = pubsched.public_like(meta, 4000, rng, kind)
    init = {o: float(rng.uniform(census[o]["quantiles"]["min"], census[o]["quantiles"]["max"])) for o in obs}
    base = mods["R8"].predict(dict(init), list(acts), {})
    r0 = np.array([x["inventory_retail"] for x in base])
    for k in F:
        t0 = time.time(); rows = mods[k].predict(dict(init), list(acts), {}); rt[k].append(time.time() - t0)
        r1 = np.array([x["inventory_retail"] for x in rows])
        for o in obs:
            if o != "inventory_retail":
                assert np.array_equal(np.array([x[o] for x in rows]), np.array([x[o] for x in base]))
        c = np.abs(r1 - r0) > 1e-9
        ch[k].append(c.mean()); dm[k].append(np.abs(r1 - r0)[c].mean() if c.any() else 0)
        bycat[k].setdefault(kind, []).append(c.mean())
for k in F:
    print(k, "public_like rows changed %.4f (retail only; %.4f of all obs)" % (np.mean(ch[k]), np.mean(ch[k]) / 3), "mean|d| on changed %.1f" % np.mean(dm[k]),
          "by cat", {c: round(float(np.mean(v)), 4) for c, v in bycat[k].items()}, "runtime max %.3f s" % max(rt[k]))
