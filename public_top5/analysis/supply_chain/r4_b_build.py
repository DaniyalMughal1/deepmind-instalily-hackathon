"""R4 builder (second pass): create new supply_chain R4 candidate folders under models/release/top5/cand4/supply_chain/
(new folders only; refuses to overwrite). Each = byte copy of the R3 public-max base predict.py (+ appended layer source for
layer candidates) and its model.json with one edit. Writes nothing else; prints each folder sha (mkvariant.folder_sha).
  r4_ship_tput     + sc_ship_tput (r4_tput_layer.py) inserted before the pub_knob retail scale
  r4_ship_tput_core + sc_ship_tput_core (r4_tputcore_layer.py): the same floor gated to pulse-like loads (recv <= 0.75, prod >= 1.2)
  r4_retail_x055   pub_knob retail scale a 0.70 -> 0.55 (no code change)"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import folder_sha  # noqa: E402

BASE = Path('models/release/top5/R3/supply_chain')
OUT = Path('models/release/top5/cand4/supply_chain')
AN = Path('public_top5/analysis/supply_chain')
TPUT = {"kind": "sc_ship_tput", "K_R": 55.0, "K_P": 30.0, "F_CAP": 25.0, "J0": 4, "O_MIN": 35.0, "K_POST": 4}
CORE = dict(TPUT, kind="sc_ship_tput_core", R_MAX=0.75, P_MIN=1.2)
HDRS = {"r4_tput_layer.py": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R4 lane: sc_ship_tput (transport throughput floor on shipments while goods are in the pipe) ----\n",
        "r4_tputcore_layer.py": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R4 lane: sc_ship_tput_core (throughput floor, pulse-like loads only) ----\n"}
BANNED = ("print(", "pickle.", "sklearn", "joblib", "subprocess", "np.NaN", "np.float_")


def layer_code(fname):
    src = (AN / fname).read_text()
    doc, body = src.split('"""', 2)[1], src.split('"""', 2)[2].lstrip('\n')
    return HDRS[fname] + ''.join('# ' + ln + '\n' for ln in doc.strip().splitlines()) + body


def build(name):
    out = OUT / name
    if out.exists():
        sys.exit('refusing: %s exists' % out)
    pred = (BASE / 'predict.py').read_text()
    model = json.loads((BASE / 'model.json').read_text())
    chain = model['structure']
    assert chain[-1]['kind'] == 'pub_knob' and chain[-1]['ops'][0]['obs'] == 'inventory_retail'
    if name == 'r4_ship_tput':
        pred += layer_code('r4_tput_layer.py')
        model['structure'] = chain[:-1] + [dict(TPUT)] + chain[-1:]
    elif name == 'r4_ship_tput_core':
        pred += layer_code('r4_tputcore_layer.py')
        model['structure'] = chain[:-1] + [dict(CORE)] + chain[-1:]
    elif name == 'r4_retail_x055':
        chain = copy.deepcopy(chain)
        assert chain[-1]['ops'][0]['a'] == 0.7
        chain[-1]['ops'][0]['a'] = 0.55
        model['structure'] = chain
    else:
        sys.exit('unknown candidate %s' % name)
    bad = [b for b in BANNED if b in pred]
    if bad:
        sys.exit('refusing: banned token(s) %s' % bad)
    out.mkdir(parents=True)
    (out / 'predict.py').write_text(pred)
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    sys.stdout.write('%s %s\n' % (name, folder_sha(out)))


if __name__ == '__main__':
    for nm in sys.argv[1:]:
        build(nm)
