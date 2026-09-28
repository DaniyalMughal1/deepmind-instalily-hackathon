"""Build epidemic Round-4 candidates on the R3 public-max base (models/release/top5/R3/epidemic) without writing
public_top5/variants (metadata goes to public_top5/analysis/epidemic/r4_build_meta.json instead).
  r4_early_lag5 : hospital admission lag 5 at reset ramping linearly to d=8 over the first 100 steps (hv2 knobs)
  r4_s0c0       : reset susceptible fraction S0 falls with the initial case reading, S0 + slope*(c0-175)/100, slope -0.05
Usage: PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/epidemic/r4_build.py [scratch_identity_dir]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import mkvariant as mv  # noqa: E402

BASE = "models/release/top5/R3/epidemic"
OUT = "models/release/top5/cand4/epidemic"

S0_LAYER = '''


# ---- R4 epidemic lane: reset susceptible fraction keyed to the initial case reading ----
def _make_epidemic_seirs_hv2s0():
    import math

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        """hv2 SEIRS + identity with S0 shifted by s0_slope per 100 initial cases above s0_cref (slope 0 = hv2)."""
        try:
            init = initial if isinstance(initial, dict) else {}
            c0 = _num(init.get("daily_cases"), st["c0_ref"])
            c0 = min(max(c0, 0.0), st["c0_hi"])
            p = dict(st["p"])
            s0 = p["S0"] + float(st.get("s0_slope", 0.0)) * (c0 - float(st.get("s0_cref", 175.0))) / 100.0
            p["S0"] = min(max(s0, 0.05), 1.0)
            st2 = dict(st)
            st2["p"] = p
            return _LAYERS["epidemic_seirs_hv2"](st2, actions, initial, out)
        except Exception:
            return dict(out)
    return apply


_LAYERS['epidemic_seirs_hv2s0'] = _make_epidemic_seirs_hv2s0()
'''


def build(name, sets, layer_src=None, out_root=OUT):
    base, out = ROOT / BASE, (ROOT / out_root / name if not Path(out_root).is_absolute() else Path(out_root) / name)
    if out.exists():
        sys.exit(f"refusing: {out} exists")
    mv.copy_model(base, out)
    for p in out.rglob("*"):
        if p.is_file():
            p.chmod(0o644)
    model = json.loads((out / "model.json").read_text())
    edits = []
    for path, val in sets:
        old = mv.set_path(model, path, val)
        edits.append({"path": path, "old": old, "new": val})
    (out / "model.json").write_text(json.dumps(model))
    if layer_src:
        (out / "predict.py").write_text((out / "predict.py").read_text() + layer_src)
    return {"out": str(out.relative_to(ROOT)) if str(out).startswith(str(ROOT)) else str(out), "base": BASE,
            "base_sha": mv.folder_sha(base), "out_sha": mv.folder_sha(out), "set": edits}


if __name__ == "__main__":
    S0_SETS = lambda slope: [("structure.0.kind", "epidemic_seirs_hv2s0"), ("structure.0.s0_slope", slope),
                             ("structure.0.s0_cref", 175.0)]
    if len(sys.argv) > 1:          # identity folder (slope 0) for knobcheck --identity, outside the repo
        sys.stdout.write(json.dumps(build("r4_s0c0_identity", S0_SETS(0.0), S0_LAYER, out_root=sys.argv[1])) + "\n")
        sys.exit(0)
    meta = [build("r4_early_lag5", [("structure.0.lag_early", 5.0), ("structure.0.lag_ramp", 100.0)]),
            build("r4_s0c0", S0_SETS(-0.05), S0_LAYER)]
    (Path(__file__).with_name("r4_build_meta.json")).write_text(json.dumps(meta, indent=1))
    sys.stdout.write(json.dumps(meta, indent=1) + "\n")
