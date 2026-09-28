"""R4 builder: create the supply_chain R4 candidate folders under models/release/top5/cand4/supply_chain/ (new folders only;
refuses to overwrite). Each = byte copy of the R3 public-max base + appended layer source(s) + structure entries inserted
before the pub_knob retail scale. Prints each folder sha (mkvariant.folder_sha)."""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import folder_sha  # noqa: E402

BASE = Path('models/release/top5/R3/supply_chain')
OUT = Path('models/release/top5/cand4/supply_chain')
AN = Path('public_top5/analysis/supply_chain')
CAP = json.loads((BASE / 'model.json').read_text())['structure'][0]['cap']
SHIP = {"kind": "sc_ship_level", "F_LO": 20.0, "F_HI": 25.0, "R_LO": 0.35, "R_HI": 0.75, "J0": 3, "O_MIN": 35.0,
        "R_MIN": 0.3, "P_MIN": 0.45}
SUP = {"kind": "sc_sup_hirecv", "cap": CAP, "R_SUP": 1.2, "O_MIN": 35.0, "P_HI": 1.2, "P0": 12.0, "D": 30.0, "G": 6.0,
       "J_G": 3, "RET": [48.0, 48.0, 30.0], "P_R": 11.6, "H_FULL": 4, "FULL_TOL": 5.0, "J_MAX": 60, "R_P": 0.6, "J_H": 20}
HDR = {"sc_ship_level": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R4 lane: sc_ship_level (transport throughput floor on shipments under load) ----\n",
       "sc_sup_hirecv": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R4 lane: sc_sup_hirecv (supplier withdrawal at load onset; staffed terminal drains, unstaffed holds) ----\n"}
SRC = {"sc_ship_level": 'r4_ship_layer.py', "sc_sup_hirecv": 'r4_sup_layer.py'}
CANDS = {"r4_ship_floor": [SHIP], "r4_sup_drain": [SUP], "r4_throughput": [SHIP, SUP]}


def layer_code(kind):
    src = (AN / SRC[kind]).read_text()
    body = src.split('"""', 2)[2].lstrip('\n')                  # drop the module docstring, keep its text as comments
    doc = src.split('"""', 2)[1]
    return HDR[kind] + ''.join('# ' + ln + '\n' for ln in doc.strip().splitlines()) + body


def build(name, layers):
    out = OUT / name
    if out.exists():
        sys.exit('refusing: %s exists' % out)
    out.mkdir(parents=True)
    pred = (BASE / 'predict.py').read_text()
    for L in layers:
        pred += layer_code(L['kind'])
    (out / 'predict.py').write_text(pred)
    model = json.loads((BASE / 'model.json').read_text())
    chain = model['structure']
    assert chain[-1]['kind'] == 'pub_knob'
    model['structure'] = chain[:-1] + [dict(L) for L in layers] + chain[-1:]
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    print(name, folder_sha(out))


if __name__ == '__main__':
    for name in (sys.argv[1:] or CANDS):
        build(name, CANDS[name])
