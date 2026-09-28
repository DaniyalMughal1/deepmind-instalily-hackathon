"""Build the hospital_queue PUBLIC_TOP5 Round-4 candidates from the public-max base R3 (copies; never edits the base).

  r4_s5ext    staffing < 5 capacity extrapolation: D x min(s,5)/5 (orientation lag up), W / EMA_30 of that (Little)
  r4_fillenv  mass-balance fill envelope on the queue (realistic capacity law + elective admission at low queue)
  r4_dcap     discharges capped at (1 + delta) x the mean service-capacity law where the queue has work (qmin)
  --scratch   build into the session scratchpad instead (parity / identity checks)
Prints {name: {folder, sha}}."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "public_top5" / "tools"))
from mkvariant import folder_sha  # noqa: E402

BASE = ROOT / "models/release/top5/R3/hospital_queue"
OUT = ROOT / "models/release/top5/cand4/hospital_queue"
SCR = Path("/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/cand4")
FORBID = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")


def cap_params():
    """Mean capacity law refit (r4_capmean2_f0.json) with the dg <= 0.4 overtime factor raised to b0 = 1.0 (overtime
    doubles work at dg 0.4: E101A 9.41 vs 4.7, E103L t787 22.3 vs ~11), so the cap stays an upper bound there."""
    p = json.loads((HERE / "r4_capmean2_f0.json").read_text())
    return {"g_knots": p["g_knots"], "g": [round(float(v), 5) for v in p["g"]], "b": [1.0, round(float(p["b"][1]), 5)]}


SPECS = {
    "r4_s5ext": ("r4_s5ext_layer.py.txt", lambda: {"kind": "hq_s5ext_r4", "S0": 5.0, "tau_o": 10.0, "tau_w": 30.0,
                                                  "w_mult_max": 5.0}),
    "r4_fillenv": ("r4_fillenv_layer.py.txt", lambda: dict({"kind": "hq_fillenv_r4"}, **json.loads((HERE / "r4_fillenv_params.json").read_text()))),
    "r4_dcap": ("r4_dcap_layer.py.txt", lambda: dict({"kind": "hq_dcap_r4", "delta": 0.1, "qmin": 60.0, "tau_o": 10.0}, **cap_params())),
}


def make(name, root, overrides=None):
    layer_file, entry_fn = SPECS[name.split("@")[0]]
    d = root / name.replace("@", "_")
    d.mkdir(parents=True, exist_ok=False)
    src = (BASE / "predict.py").read_text() + (HERE / layer_file).read_text()
    for bad in FORBID:
        assert bad not in src, bad
    (d / "predict.py").write_text(src)
    m = json.loads((BASE / "model.json").read_text())
    entry = entry_fn()
    entry.update(overrides or {})
    assert isinstance(m["structure"], list) and m["structure"][-1]["kind"] == "hq_dglevel_top5"
    m["structure"] = m["structure"] + [entry]
    m["version"] = "top5-cand4"
    (d / "model.json").write_text(json.dumps(m))
    for p in d.iterdir():
        p.chmod(0o644)
    return {"folder": str(d.relative_to(ROOT)) if ROOT in d.parents else str(d), "sha": folder_sha(d), "entry": entry}


if __name__ == "__main__":
    args = sys.argv[1:]
    root = SCR if "--scratch" in args else OUT
    ov = {}
    for a in args:
        if a.startswith("--set="):
            k, v = a[6:].split("=", 1)
            ov[k] = json.loads(v)
    res = {}
    for name in [a for a in args if not a.startswith("--")]:
        res[name] = make(name, root, ov)
    sys.stdout.write(json.dumps(res, indent=1) + "\n")
