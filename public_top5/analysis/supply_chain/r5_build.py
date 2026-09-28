"""R5/R6 builder: supply_chain candidate folders under models/release/top5/cand5/supply_chain/ (new folders only; refuses
to overwrite). Each = byte copy of a base folder (the R4 public-max base or an r5 folder) + appended layer source(s) +
structure entries inserted before the trailing pub_knob retail scale (optionally with a new retail scale a).
Prints each folder sha (mkvariant.folder_sha).

  .venv/bin/python public_top5/analysis/supply_chain/r5_build.py <name> [...]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import folder_sha  # noqa: E402

R4 = Path('models/release/top5/R4/supply_chain')
OUT = Path('models/release/top5/cand5/supply_chain')
AN = Path('public_top5/analysis/supply_chain')
CAP = json.loads((R4 / 'model.json').read_text())['structure'][0]['cap']
SUP = {"kind": "sc_sup_hirecv", "cap": CAP, "R_SUP": 1.2, "O_MIN": 35.0, "P_HI": 1.2, "P0": 12.0, "D": 30.0, "G": 6.0,
       "J_G": 3, "RET": [48.0, 48.0, 30.0], "P_R": 11.6, "H_FULL": 4, "FULL_TOL": 5.0, "J_MAX": 60, "R_P": 0.6, "J_H": 20}
HDR = {"sc_sup_hirecv": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R5 lane: sc_sup_hirecv (supplier withdrawal at load onset; staffed terminal drains, unstaffed holds) ----\n",
       "sc_ret_post": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R6 lane: sc_ret_post (post-load retail stock balance: shipments in, demand out) ----\n"}
SRC = {"sc_sup_hirecv": 'r4_sup_layer.py', "sc_ret_post": 'r5_ret_layer.py'}
RP = {"kind": "sc_ret_post", "D": 27.7, "W": 1.0}
A = OUT / 'r5_sup_drain'
CANDS = {"r5_sup_drain": (R4, [SUP]), "r6_ret_post_onA": (A, [RP]), "r6_ret_post_alone": (R4, [RP])}


def layer_code(kind):
    src = (AN / SRC[kind]).read_text()
    body = src.split('"""', 2)[2].lstrip('\n')                  # drop the module docstring, keep its text as comments
    doc = src.split('"""', 2)[1]
    return HDR[kind] + ''.join('# ' + ln + '\n' for ln in doc.strip().splitlines()) + body


def build(name, base, layers, retail_a=None):
    out = OUT / name
    if out.exists():
        sys.exit('refusing: %s exists' % out)
    base = Path(base)
    pred = (base / 'predict.py').read_text()
    model = json.loads((base / 'model.json').read_text())
    chain = model['structure']
    assert chain[-1]['kind'] == 'pub_knob'
    for L in layers:
        if ('_LAYERS["%s"]' % L['kind']) not in pred:
            pred += layer_code(L['kind'])
    model['structure'] = chain[:-1] + [dict(L) for L in layers] + chain[-1:]
    if retail_a is not None:
        op = model['structure'][-1]['ops'][0]
        assert op['obs'] == 'inventory_retail' and op['type'] == 'affine'
        op['a'] = float(retail_a)
    out.mkdir(parents=True)
    (out / 'predict.py').write_text(pred)
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    print(name, folder_sha(out))


if __name__ == '__main__':
    for name in sys.argv[1:]:
        build(name, *CANDS[name])
