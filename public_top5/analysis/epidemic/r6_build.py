"""Build R6/R7 epidemic candidates into models/release/top5/cand6/epidemic (copy + append; never touches a base).
  r6_d825            : byte-identical copy of cand5/epidemic/r6_d825_onA (R5 + admission lag d 8 -> 8.25)
  r7_vacpress_onA    : r6_d825 + clinic availability under hospital pressure (brief: "vaccination uses a shared clinic
                       workforce ... hospital pressure reduces clinic availability"): two-pass wrapper around
                       epidemic_seirs_hv2s0; pass 1 gives beds H1; pass 2 reruns with vaccination_rate * (1 - kH (H1[t-1]/cap)^pw)
                       and kv * kv_mult (kv_mult 1.2, kH 0.6, pw 2). Falls back to hv2s0 on any failure.
  r7_vacpress_alone  : R5 + the same wrapper.
Evidence: scratchpad ep_vac.py (all local rows +0.0057 at public-proxy sigma C10/H4, every vaccinated run positive; but
daily_cases late t>1150 -0.014 and 300-1150 -0.007 per row: negative late case evidence). Metadata -> r6_build_meta.json."""
import json, shutil, sys
from pathlib import Path
ROOT = Path("<repo>")
R5 = ROOT / "models/release/top5/R5/epidemic"
A_SRC = ROOT / "models/release/top5/cand5/epidemic/r6_d825_onA"
OUT = ROOT / "models/release/top5/cand6/epidemic"
sys.path.insert(0, str(ROOT / "public_top5/tools"))
from mkvariant import folder_sha  # noqa: E402

VP_SRC = '''


# ---- R7 epidemic lane: clinic availability under hospital pressure (vaccination throughput) ----
def _make_epidemic_seirs_hv2vp():
    import math

    import numpy as np

    def _num(v, default):
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        return x if math.isfinite(x) else default

    def apply(st, actions, initial, out):
        """Pass 1: hv2s0 beds H1. Pass 2: hv2s0 with kv * kv_mult and vaccination_rate scaled by
        1 - kH * clip(H1[t-1] / cap, 0, 1) ** pw (H1[-1] = initial beds). Falls back to pass 1 on any failure."""
        base = _LAYERS["epidemic_seirs_hv2s0"]
        first = base(st, actions, initial, out)
        try:
            n = len(actions)
            init = initial if isinstance(initial, dict) else {}
            cap = float(st["cap"])
            h0 = min(max(_num(init.get("hospital_load"), st["h0_ref"]), 0.0), cap)
            h1 = np.asarray(first["hospital_load"], dtype=float)
            hp = np.concatenate([[h0], h1[:-1]]) if n else h1
            mult = 1.0 - float(st["vp_kH"]) * np.clip(hp / cap, 0.0, 1.0) ** float(st["vp_pw"])
            lo, hi = st["bounds"]["vaccination_rate"]
            ref = st["ref"]["vaccination_rate"]
            acts = []
            for i, a in enumerate(actions):
                b = dict(a) if isinstance(a, dict) else {}
                v = _num(b.get("vaccination_rate", ref), ref)
                v = lo if v < lo else (hi if v > hi else v)
                b["vaccination_rate"] = v * float(mult[i])
                acts.append(b)
            p = dict(st["p"])
            p["kv"] = p["kv"] * float(st["vp_kv_mult"])
            st2 = dict(st)
            st2["p"] = p
            second = base(st2, acts, initial, out)
            c2 = np.asarray(second["daily_cases"], dtype=float)
            h2 = np.asarray(second["hospital_load"], dtype=float)
            if c2.shape == (n,) and h2.shape == (n,) and np.all(np.isfinite(c2)) and np.all(np.isfinite(h2)):
                return second
        except Exception:
            pass
        return first
    return apply


_LAYERS['epidemic_seirs_hv2vp'] = _make_epidemic_seirs_hv2vp()
'''
VP = {"vp_kv_mult": 1.2, "vp_kH": 0.6, "vp_pw": 2.0}


def make(dst, src, extra, edit):
    dst.mkdir(parents=True, exist_ok=False)
    (dst / "predict.py").write_text((src / "predict.py").read_text() + extra)
    m = json.loads((src / "model.json").read_text())
    edit(m)
    (dst / "model.json").write_text(json.dumps(m))


def edit_vp(m):
    s0 = m["structure"][0]
    assert s0["kind"] == "epidemic_seirs_hv2s0"
    s0["kind"] = "epidemic_seirs_hv2vp"
    s0.update(VP)


meta = []
a = OUT / "r6_d825"
a.mkdir(parents=True, exist_ok=False)
for f in ("predict.py", "model.json"):
    shutil.copyfile(A_SRC / f, a / f)
meta.append({"out": str(a.relative_to(ROOT)), "base": str(R5.relative_to(ROOT)), "base_sha": folder_sha(R5), "out_sha": folder_sha(a),
             "copy_of": str(A_SRC.relative_to(ROOT)), "copy_sha": folder_sha(A_SRC)})
b = OUT / "r7_vacpress_onA"
make(b, a, VP_SRC, edit_vp)
meta.append({"out": str(b.relative_to(ROOT)), "base": str(a.relative_to(ROOT)), "base_sha": folder_sha(a), "out_sha": folder_sha(b)})
c = OUT / "r7_vacpress_alone"
make(c, R5, VP_SRC, edit_vp)
meta.append({"out": str(c.relative_to(ROOT)), "base": str(R5.relative_to(ROOT)), "base_sha": folder_sha(R5), "out_sha": folder_sha(c)})
(Path(__file__).with_name("r6_build_meta.json")).write_text(json.dumps(meta, indent=1))
for x in meta:
    print(x)
