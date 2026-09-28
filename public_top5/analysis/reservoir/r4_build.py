"""Build R4 reservoir candidates from the R3 public-max folder (copy + edit; never touches the base)."""
import json, shutil, sys
from pathlib import Path
ROOT = Path("<repo>")
BASE = ROOT / "models/release/top5/R3/reservoir"
OUT = ROOT / "models/release/top5/cand4/reservoir"
SCR = Path("/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ident")

QAER_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 candidate layer (res_qaer)
# Low-aeration outlet-quality loss. Aeration drives oxygen transfer and mixing; sustained low aeration lowers outlet
# quality below the corridor readout. Memory X = EMA_tau(aeration) starts at the reference aeration (1.0) on every
# reset (fixed reference profile), and quality drops by g * max(0, th - X). Fitted on t <= 1150 rows only
# (E103L t 1086-1150 under aeration 0.09); out-of-sample support: the E103L continuation t > 1150 (pulse at aeration 0,
# then recovery at 0.5). Every other observable is unchanged.
def _res_qaer(st, actions, initial, out):
    ref = float(st.get("ref", 1.0))
    aer = np.array([min(max(_num(a.get("aeration"), ref), 0.0), 1.0) for a in actions], dtype=float)
    mem = ema(aer, float(st["tau"]), ref)
    q = np.asarray(out["quality"], dtype=float) - float(st["g"]) * np.maximum(0.0, float(st["th"]) - mem)
    out["quality"] = np.clip(q, float(st.get("lo", 0.0)), float(st.get("hi", 1.0)))
    return out


_LAYERS["res_qaer"] = _res_qaer
'''

QINIT_SRC = '''

# ------------------------------------------------------------------ PUBLIC_TOP5_PUSH R4 candidate layer (res_qinit)
# Initial-quality transient. After a reset the outlet quality relaxes from the (observed) initial reading toward the
# operating level within ~10 ticks. The base readout's reset transient is the P1 pilot's (reading q0ref = 0.7958); this
# layer adds (q0 - q0ref) * d**t, t = 1..n, so episodes that start cleaner begin higher. d fitted leave-one-run-out
# (0.80-0.825 on every fold). The reading is clipped to [q0lo, q0hi]. Every other observable is unchanged.
def _res_qinit(st, actions, initial, out):
    n = len(actions)
    q0ref = float(st["q0ref"])
    q0 = min(max(_num((initial or {}).get("quality"), q0ref), float(st.get("q0lo", 0.7))), float(st.get("q0hi", 1.0)))
    t = np.arange(1, n + 1, dtype=float)
    q = np.asarray(out["quality"], dtype=float) + (q0 - q0ref) * float(st["d"]) ** t
    out["quality"] = np.clip(q, float(st.get("lo", 0.0)), float(st.get("hi", 1.0)))
    return out


_LAYERS["res_qinit"] = _res_qinit
'''


def make(dst, src_append=None, layer=None, set_int=None):
    if dst.exists():
        sys.exit(f"refusing: {dst} exists")
    dst.mkdir(parents=True)
    for f in ("predict.py", "model.json"):
        shutil.copyfile(BASE / f, dst / f)
    model = json.loads((dst / "model.json").read_text())
    if set_int is not None:
        model["obs"]["quality"]["intercept"] = set_int
    if layer is not None:
        model["structure"].append(layer)
        (dst / "predict.py").write_text((dst / "predict.py").read_text() + src_append)
    (dst / "model.json").write_text(json.dumps(model))


if __name__ == "__main__":
    which = sys.argv[1]
    if which == "qvertex":
        make(OUT / "r4_qvertex", set_int=0.9399399525436614)
    elif which == "qaer":
        make(OUT / "r4_qaer", QAER_SRC, {"kind": "res_qaer", "g": 0.04, "th": 0.4, "tau": 60.0, "ref": 1.0, "lo": 0.0, "hi": 1.0})
    elif which == "qinit":
        make(OUT / "r4_qinit", QINIT_SRC, {"kind": "res_qinit", "q0ref": 0.795832959921845, "d": 0.8, "q0lo": 0.7, "q0hi": 1.0, "lo": 0.0, "hi": 1.0})
    elif which == "ident_qaer":
        make(SCR / "qaer_g0", QAER_SRC, {"kind": "res_qaer", "g": 0.0, "th": 0.4, "tau": 60.0, "ref": 1.0, "lo": 0.0, "hi": 1.0})
    elif which == "ident_qinit":
        make(SCR / "qinit_d0", QINIT_SRC, {"kind": "res_qinit", "q0ref": 0.795832959921845, "d": 0.0, "q0lo": 0.7, "q0hi": 1.0, "lo": 0.0, "hi": 1.0})
    elif which.startswith("scr_qaer_"):
        g = float(which.split("_")[-1])
        make(SCR / f"qaer_{g}", QAER_SRC, {"kind": "res_qaer", "g": g, "th": 0.4, "tau": 60.0, "ref": 1.0, "lo": 0.0, "hi": 1.0})
