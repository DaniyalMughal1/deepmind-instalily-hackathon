"""PUBLIC_TOP5 Wednesday reservoir candidates (writes only new folders under models/release/top5/candW/reservoir/).

w1_capaer040 : R8 with structure[0] reservoir_sf -> res_sf_capaer (the R6 layer, verbatim code) scaled to s = 0.40 of R6:
               a0 0.35 -> 0.14, g_a 1.2 -> 0.48, tau_a 150. Public R5 -> R6 (s = 1) was -0.0018; the public proxy
               (40 public_like episodes, truth sigma = pooled SD) says s = 1 overshoots and every truth shape consistent
               with -0.0018 puts the vertex near s 0.4-0.5 (deep-drawdown equilibrium ~+25 above R8's ~240).
w2_inlow_*   : inflow += a * clip((Lhi - L_prev) / (Lhi - Llo), 0, 1), L_prev = previous-step model level (L0 at s=0);
               a 0.08, Lhi 700, Llo 600. Local support: E103L continuation (t > 1150, out of the R8 fit) at model
               level < 600 reads +0.088 above the R8 inflow (107 rows); rows 600-700 +0.01-0.02; >= 750 ~0.
               Plateau (no extrapolation below 600). Level/outflow unchanged.
"""
import hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "models/release/top5/R8/reservoir"
R6 = ROOT / "models/release/top5/R6/reservoir"
OUT = ROOT / "models/release/top5/candW/reservoir"

def r6_layer_src():
    s = (R6 / "predict.py").read_text()
    a = s.index("# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R6 candidate layer (res_sf_capaer)")
    b = s.index('_LAYERS["res_sf_capaer"] = _res_sf_capaer') + len('_LAYERS["res_sf_capaer"] = _res_sf_capaer')
    return "\n\n" + s[a:b] + "\n"

INLOW_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH W2 candidate layer (res_inlow)
# Low-level inflow plateau. Below ~700 the inflow gauge reads above the river clock (E103L continuation t > 1150, out of
# the R8 fit: +0.088 at model level < 600, +0.01-0.02 at 600-700, ~0 above 750). inflow += a * clip((Lhi - Lp) /
# (Lhi - Llo), 0, 1), Lp = previous-step model level (the reset reading at s = 0). Plateau below Llo, no extrapolation.
# Level and outflow unchanged.
def _res_inlow(st, actions, initial, out):
    n = len(actions)
    lv = np.asarray(out["level"], dtype=float)
    l0 = min(max(_num(initial.get("level"), float(st["L0_default"])), 0.0), float(st["Lcap"]) + 10.0)
    prev = np.concatenate([[l0], lv[:-1]])[:n]
    hi, lo = float(st["Lhi"]), float(st["Llo"])
    w = np.clip((hi - prev) / (hi - lo), 0.0, 1.0)
    out["inflow"] = np.asarray(out["inflow"], dtype=float) + float(st["a"]) * w
    return out


_LAYERS["res_inlow"] = _res_inlow
'''

def sha(folder):
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(folder).as_posix().encode()); h.update(p.read_bytes())
    return h.hexdigest()

def build(name, base_dir, capaer, inlow):
    out = OUT / name
    if out.exists():
        sys.exit(f"exists: {out}")
    out.mkdir(parents=True)
    src = (base_dir / "predict.py").read_text()
    model = json.loads((base_dir / "model.json").read_text())
    if capaer and "res_sf_capaer" not in src:
        src += r6_layer_src()
    if capaer:
        st0 = dict(model["structure"][0]); assert st0["kind"] == "reservoir_sf"
        st0.update(kind="res_sf_capaer", a0=0.35 * 0.40, g_a=1.2 * 0.40, tau_a=150.0)
        model["structure"][0] = st0
    if inlow:
        src += INLOW_SRC
        model["structure"].append({"kind": "res_inlow", "a": 0.08, "Lhi": 700.0, "Llo": 600.0,
                                   "L0_default": model["structure"][0]["L0_default"], "Lcap": model["structure"][0]["Lcap"]})
    (out / "predict.py").write_text(src)
    (out / "model.json").write_text(json.dumps(model, indent=1))
    return {"out": str(out.relative_to(ROOT)), "base": str(base_dir.relative_to(ROOT)), "base_sha": sha(base_dir), "out_sha": sha(out)}

if __name__ == "__main__":
    meta = [build("w1_capaer040", BASE, True, False)]
    meta.append(build("w2_inlow_onA", OUT / "w1_capaer040", False, True))
    meta.append(build("w2_inlow_alone", BASE, False, True))
    (ROOT / "public_top5/analysis/reservoir/w_build_meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))
