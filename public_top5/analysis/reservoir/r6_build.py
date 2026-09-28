"""Build R6/R7 reservoir candidates into models/release/top5/cand6/reservoir (copy + append; never touches a base).
  r6_capaer          : R5 + outlet capacity fouling keyed to aeration memory. structure[0] reservoir_sf -> res_sf_capaer:
                       capacity = cap0 + cap1 (L - 800) + a0 - g (1 - X), X = EMA_tau(aeration) from 1.0 at reset
                       (a0 0.35, g 1.2, tau 150). Falls back to reservoir_sf on any failure.
  r7_bankret_onA     : r6_capaer + res_bankret_ca (bank-return inflow beta 0.01, th 30, on the capaer path)
  r7_bankret_alone   : byte-identical copy of cand5/reservoir/r6_bankret_onA (R5 + res_bankret)
Evidence: scratchpad res_capaer.py (fit rows t<=1150 level/outflow +0.005/+0.0045, late t>1150 +0.29/+0.06 per row at
public-proxy sigma 20/1.0). Metadata -> r6_build_meta.json (this folder)."""
import hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path("<repo>")
R5 = ROOT / "models/release/top5/R5/reservoir"
OUT = ROOT / "models/release/top5/cand6/reservoir"
sys.path.insert(0, str(ROOT / "public_top5/tools"))
from mkvariant import folder_sha  # noqa: E402

CAPAER_SRC = '''


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R6 candidate layer (res_sf_capaer)
# Outlet capacity fouling keyed to aeration memory. Same volume balance as reservoir_sf, but the delivery capacity is
# cap0 + cap1 (L - 800) + a0 - g (1 - X), X = EMA_tau(aeration) starting at the reference aeration 1.0 on every reset.
# Capacity-limited rows after long high aeration run above the fitted line (P1 t 201-260: +0.35; E103L t 877-891: +0.1)
# and after long low aeration below it (E103L t 504-551: -0.2; continuation t 1151-1205 after 200 steps at aeration
# 0.38/0.09: -0.47, out of sample). Falls back to the unchanged reservoir_sf path on any failure.
def _res_capaer_path(st, actions, initial):
    n = len(actions)
    L0 = _reservoir_level0(st, initial)
    inflow = _clock(st, n, L0)
    req = _control(st, actions, "release_rate") + _control(st, actions, "irrigation_allocation")
    aer = np.array([min(max(_num(a.get("aeration"), 1.0), 0.0), 1.0) for a in actions], dtype=float)
    x = ema(aer, float(st["tau_a"]), 1.0)
    off = float(st["a0"]) - float(st["g_a"]) * (1.0 - x)
    c, k, tau_g, cap0, cap1, lcap = st["c"], st["k"], st["tauG"], st["cap0"], st["cap1"], st["Lcap"]
    L, G = float(L0), float(L0) + st["goff"]
    level, outflow, gap = np.empty(n), np.empty(n), np.empty(n)
    for i in range(n):
        gap[i] = G - L
        deliv = max(0.0, min(req[i], cap0 + cap1 * (L - 800.0) + off[i]))
        Ln = L + inflow[i] - deliv - c * L - k * (L - G)
        G += (L - G) / tau_g
        spill = max(0.0, Ln - lcap)
        L = min(max(Ln - spill, 0.0), lcap)
        level[i], outflow[i] = L, deliv + spill
    return level, outflow, inflow, gap


def _res_sf_capaer(st, actions, initial, out):
    try:
        level, outflow, inflow, _ = _res_capaer_path(st, actions, initial)
        if not (np.all(np.isfinite(level)) and np.all(np.isfinite(outflow))):
            raise ValueError("non-finite")
        out.update(level=level, inflow=inflow, outflow=outflow)
        return out
    except Exception:
        return _reservoir_sf(st, actions, initial, out)


_LAYERS["res_sf_capaer"] = _res_sf_capaer
'''

BANKCA_SRC = '''


# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R7 candidate layer (res_bankret_ca)
# Bank-return inflow on the res_sf_capaer path: observed inflow += beta * max(0, G - L - th) with G, L the start-of-step
# bank head and pool of the capaer volume balance (same law and parameters as res_bankret, beta 0.01, th 30).
def _res_bankret_ca(st, actions, initial, out):
    _, _, _, gap = _res_capaer_path(st, actions, initial)
    ex = float(st["beta"]) * np.maximum(0.0, gap - float(st["th"]))
    out["inflow"] = np.asarray(out["inflow"], dtype=float) + ex
    return out


_LAYERS["res_bankret_ca"] = _res_bankret_ca
'''

CAPAER = {"a0": 0.35, "g_a": 1.2, "tau_a": 150.0}


def make(dst, src_py_extra, edit):
    dst.mkdir(parents=True, exist_ok=False)
    (dst / "predict.py").write_text((R5 / "predict.py").read_text() + src_py_extra)
    m = json.loads((R5 / "model.json").read_text())
    edit(m)
    (dst / "model.json").write_text(json.dumps(m))


def edit_a(m):
    s0 = m["structure"][0]
    assert s0["kind"] == "reservoir_sf"
    s0["kind"] = "res_sf_capaer"
    s0.update(CAPAER)


def edit_b(m):
    edit_a(m)
    b = dict(m["structure"][0])
    b["kind"] = "res_bankret_ca"
    b["beta"], b["th"] = 0.01, 30.0
    m["structure"].append(b)


meta = []
a = OUT / "r6_capaer"
make(a, CAPAER_SRC, edit_a)
meta.append({"out": str(a.relative_to(ROOT)), "base": str(R5.relative_to(ROOT)), "base_sha": folder_sha(R5), "out_sha": folder_sha(a)})
b = OUT / "r7_bankret_onA"
make(b, CAPAER_SRC + BANKCA_SRC, edit_b)
meta.append({"out": str(b.relative_to(ROOT)), "base": str(a.relative_to(ROOT)), "base_sha": folder_sha(a), "out_sha": folder_sha(b)})
c = OUT / "r7_bankret_alone"
src = ROOT / "models/release/top5/cand5/reservoir/r6_bankret_onA"
c.mkdir(parents=True, exist_ok=False)
for f in ("predict.py", "model.json"):
    shutil.copyfile(src / f, c / f)
meta.append({"out": str(c.relative_to(ROOT)), "base": str(R5.relative_to(ROOT)), "base_sha": folder_sha(R5), "out_sha": folder_sha(c),
             "copy_of": str(src.relative_to(ROOT)), "copy_sha": folder_sha(src)})
(Path(__file__).with_name("r6_build_meta.json")).write_text(json.dumps(meta, indent=1))
for x in meta:
    print(x)
