"""Build R5/R6 reservoir candidates (copy + edit; never touches any base). Metadata -> r5_build_meta.json (this folder).
  r5_qv_qaer02        : R3 + quality intercept q_vertex (0.9399399525436614) + res_qaer g=0.02 (th 0.4, tau 60)
  r6_bankret_onA      : r5_qv_qaer02 + res_bankret (observed inflow += 0.01*max(0, G-L-30); level unchanged)
  r6_bankret_alone    : R3 + res_bankret
"""
import json, shutil, hashlib, sys
from pathlib import Path
ROOT = Path("<repo>")
R3 = ROOT / "models/release/top5/R3/reservoir"
OUT = ROOT / "models/release/top5/cand5/reservoir"
sys.path.insert(0, str(ROOT / "public_top5/tools"))
from mkvariant import folder_sha  # noqa: E402

QAER_SRC = (ROOT / "models/release/top5/cand4/reservoir/r4_qaer/predict.py").read_text().split(
    "# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 candidate layer (res_qaer)")[1]
QAER_SRC = "\n\n# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 candidate layer (res_qaer)" + QAER_SRC
BANK_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R6 candidate layer (res_bankret)
# Bank-return inflow. During a drawdown the bank head G (the reservoir_sf bank store) sits well above the pool L and
# seepage returns to the reservoir; the inflow gauge reads it. Observed inflow += beta * max(0, G - L - th), G and L from
# the unchanged reservoir_sf path (start-of-step values). Level and outflow are unchanged. Fitted th=30, beta=0.01 on
# t <= 1150; late support: E103L continuation t > 1150 (drawdown to L ~ 600).
def _res_bankret(st, actions, initial, out):
    n = len(actions)
    L0 = _reservoir_level0(st, initial)
    inflow = _clock(st, n, L0)
    req = _control(st, actions, "release_rate") + _control(st, actions, "irrigation_allocation")
    c, k, tau_g, cap0, cap1, lcap = st["c"], st["k"], st["tauG"], st["cap0"], st["cap1"], st["Lcap"]
    beta, th = float(st["beta"]), float(st["th"])
    L, G = float(L0), float(L0) + st["goff"]
    ex = np.empty(n)
    for i in range(n):
        ex[i] = beta * max(0.0, G - L - th)
        deliv = max(0.0, min(req[i], cap0 + cap1 * (L - 800.0)))
        Ln = L + inflow[i] - deliv - c * L - k * (L - G)
        G += (L - G) / tau_g
        spill = max(0.0, Ln - lcap)
        L = min(max(Ln - spill, 0.0), lcap)
    out["inflow"] = np.asarray(out["inflow"], dtype=float) + ex
    return out


_LAYERS["res_bankret"] = _res_bankret
'''


def copy(src, dst):
    dst.mkdir(parents=True, exist_ok=False)
    for f in ("predict.py", "model.json"):
        shutil.copy2(src / f, dst / f)
        (dst / f).chmod(0o644)


def add_qaer(d, g):
    m = json.loads((d / "model.json").read_text())
    m["obs"]["quality"]["intercept"] = 0.9399399525436614
    m["structure"].append({"kind": "res_qaer", "g": g, "tau": 60.0, "th": 0.4, "ref": 1.0, "lo": 0.0, "hi": 1.0})
    (d / "model.json").write_text(json.dumps(m))
    (d / "predict.py").write_text((d / "predict.py").read_text() + QAER_SRC)


def add_bank(d):
    m = json.loads((d / "model.json").read_text())
    sf = m["structure"][0]
    assert sf["kind"] == "reservoir_sf"
    lay = {"kind": "res_bankret", "beta": 0.01, "th": 30.0}
    for key in ("bounds", "ref", "P", "b", "a", "L0_default", "c", "k", "tauG", "goff", "cap0", "cap1", "Lcap"):
        lay[key] = sf[key]
    m["structure"].append(lay)
    (d / "model.json").write_text(json.dumps(m))
    (d / "predict.py").write_text((d / "predict.py").read_text() + BANK_SRC)


meta = []
A = OUT / "r5_qv_qaer02"
copy(R3, A); add_qaer(A, 0.02)
meta.append({"out": str(A.relative_to(ROOT)), "base": str(R3.relative_to(ROOT)), "base_sha": folder_sha(R3), "out_sha": folder_sha(A)})
B1 = OUT / "r6_bankret_onA"
copy(A, B1); add_bank(B1)
meta.append({"out": str(B1.relative_to(ROOT)), "base": str(A.relative_to(ROOT)), "base_sha": folder_sha(A), "out_sha": folder_sha(B1)})
B2 = OUT / "r6_bankret_alone"
copy(R3, B2); add_bank(B2)
meta.append({"out": str(B2.relative_to(ROOT)), "base": str(R3.relative_to(ROOT)), "base_sha": folder_sha(R3), "out_sha": folder_sha(B2)})
(ROOT / "public_top5/analysis/reservoir/r5_build_meta.json").write_text(json.dumps(meta, indent=1))
sys.stdout.write(json.dumps(meta, indent=1) + "\n")
