"""Build W1/W2 power_grid candidates on the R9 public-max base (pg_tcl_load layer; params from w1_tcl_defit.py short =
leave-E103L-out fit). Writes only new folders under models/release/top5/candW/power_grid/."""
import copy, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "models/release/top5/R9/power_grid"
OUT = ROOT / "models/release/top5/candW/power_grid"
prm = json.loads(Path(sys.argv[1]).read_text())["prm"]
code = (BASE / "predict.py").read_text() + (ROOT / "public_top5/analysis/power_grid/w1_pg_tcl_layer.py.txt").read_text()
m0 = json.loads((BASE / "model.json").read_text())
names = ["s0", "k", "h", "lt0", "sg", "P", "base", "e", "lb"]
tcl = {"kind": "pg_tcl_load", **{k: float(v) for k, v in zip(names, prm)}, "nt": 16, "np": 24, "p_init": 0.8, "p_ref": 1.5,
       "p_lo": 0.0, "p_hi": 2.0, "w": 1.0, "H": 100, "p_gate": 1.2, "dp": 0.5, "lo": 63.0, "hi": 233.60418044193173,
       "note_w1": "TCL population law on load for 100 steps after a price rise to >=1.2 (post-pulse floor, delayed rebound, ~47-step oscillation); fit leave-E103L-out (w1_tcl_defit.py short)"}


def write(name, st, note):
    d = OUT / name
    d.mkdir(parents=True, exist_ok=False)
    m = copy.deepcopy(m0); m["structure"] = st; m["note_top5"] = note
    (d / "model.json").write_text(json.dumps(m))
    (d / "predict.py").write_text(code)


S = m0["structure"]
# A: R9 + pg_tcl_load appended last (load only; lo=63 keeps the physical floor)
write("w1_tcl_load", S + [tcl], "W1 w1_tcl_load: R9 + pg_tcl_load (TCL population load law, 100-step post-price-rise windows, w 1.0)")
# B_onA: A with the TCL layer ALSO feeding the frequency law (inserted before pg_freq_ll; final load identical to A)
tclf = dict(tcl); tclf["note_w1"] = "copy before pg_freq_ll so the frequency law sees the TCL load"
write("w2_tclfreq_onA", S[:4] + [tclf] + S[4:] + [tcl], "W2 w2_tclfreq_onA: A + frequency law driven by the TCL load")
# B_alone: R9 + frequency law driven by the TCL load; load restored to R9 by re-running pg_load_pd + floor 63 after it
write("w2_tclfreq_alone", S[:4] + [tclf] + S[4:6] + [S[3], S[6]], "W2 w2_tclfreq_alone: R9 + frequency law driven by the TCL load (load = R9)")
print("built")
