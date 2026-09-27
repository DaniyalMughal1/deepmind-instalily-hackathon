"""Build epidemic hv2 candidates (PUBLIC_TOP5 R3 lane): base R1 (st3 + d=8) with the epidemic_seirs layer re-registered
as epidemic_seirs_hv2, identical code except the hospital path gains three optional knobs (neutral = bit-identical):
  wl_ab      waiting referrals leave the waiting list at this rate per step (0 = base)
  lag_early  admission lag at reset, ramping linearly to d over the first lag_ramp steps (None = base)
  d          may be fractional (linear interpolation between neighbouring lags)
Usage: .venv/bin/python public_top5/analysis/epidemic/build_hv2.py <out_dir> '<json params>'
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
import mkvariant  # noqa: E402

BASE = ROOT / "models/release/top5/R1/epidemic"

NEW_HOSP = '''    def hosp_path(C, h0, c0, a, invT, d, cap, q, ab=0.0, de=None, K=0.0):
        """Beds from cases through the identity with cap and waiting list. C[-1] = c0, C[< -1] = q c0 (pre-history).
        hv2: waiting referrals leave the list at rate ab per step; the admission lag may be fractional (linear
        interpolation of neighbouring lags) and may ramp linearly from de at reset to d over the first K steps."""
        n = len(C)
        rho = 1.0 - invT
        H = h0
        W = 0.0
        out = [0.0] * n
        pre = q * c0
        keep = 1.0 - ab
        for t in range(n):
            lag = d if (de is None or K <= 0 or t >= K) else de + (d - de) * (t / K)
            k0 = int(math.floor(lag))
            f = lag - k0
            j = t - 1 - k0
            cj = C[j] if j >= 0 else (c0 if j == -1 else pre)
            if f > 0.0:
                j2 = j - 1
                cj2 = C[j2] if j2 >= 0 else (c0 if j2 == -1 else pre)
                cj = (1.0 - f) * cj + f * cj2
            hn = rho * H + a * cj + W
            if hn > cap:
                W = (hn - cap) * keep
                hn = cap
            else:
                W = 0.0
            H = hn
            out[t] = hn
        return out
'''

OLD_CALL = '''            H = np.asarray(hosp_path(C.tolist(), h0, c0, float(st["a"]), float(st["invT"]), int(st["d"]),
                                     float(st["cap"]), float(st["q"])), float)'''
NEW_CALL = '''            de = st.get("lag_early")
            H = np.asarray(hosp_path(C.tolist(), h0, c0, float(st["a"]), float(st["invT"]), float(st["d"]),
                                     float(st["cap"]), float(st["q"]), float(st.get("wl_ab", 0.0)),
                                     None if de is None else float(de), float(st.get("lag_ramp", 0.0))), float)'''


def layer_src(src):
    i = src.index("def _make_epidemic_seirs():")
    j = src.index("_LAYERS['epidemic_seirs'] = _make_epidemic_seirs()")
    body = src[i:j].rstrip() + "\n"
    h0 = body.index("    def hosp_path(")
    h1 = body.index("    def apply(")
    body = body[:h0] + NEW_HOSP + "\n" + body[h1:]
    assert OLD_CALL in body
    body = body.replace(OLD_CALL, NEW_CALL)
    body = body.replace("def _make_epidemic_seirs():", "def _make_epidemic_seirs_hv2():")
    body = body.replace('KIND = "epidemic_seirs"', 'KIND = "epidemic_seirs_hv2"')
    head = ("\n\n# ---- PUBLIC_TOP5 R3 epidemic_seirs_hv2: epidemic_seirs verbatim except the hospital path "
            "(waiting-list drain wl_ab, early-lag ramp lag_early/lag_ramp, fractional d); neutral knobs = bit-identical ----\n")
    return head + body + "\n\n_LAYERS['epidemic_seirs_hv2'] = _make_epidemic_seirs_hv2()\n"


def build(out, params):
    out = Path(out)
    mkvariant.copy_model(BASE, out)
    src = (out / "predict.py").read_text()
    (out / "predict.py").write_text(src + layer_src(src))
    model = json.loads((out / "model.json").read_text())
    st = model["structure"][0]
    assert st["kind"] == "epidemic_seirs"
    st["kind"] = "epidemic_seirs_hv2"
    st.update(params)
    (out / "model.json").write_text(json.dumps(model))
    for p in out.rglob("*"):
        if p.is_file():
            p.chmod(0o644)
    return mkvariant.folder_sha(out)


if __name__ == "__main__":
    sha = build(sys.argv[1], json.loads(sys.argv[2]))
    sys.stdout.write(json.dumps({"out": sys.argv[1], "sha": sha}) + "\n")
