"""R6/R7 builder: supply_chain candidate folders under models/release/top5/cand6/supply_chain/ (new folders only; refuses to
overwrite). Each = byte copy of a base folder (the R5 public-max base, an r6 folder, or a cand5 folder) + appended layer
source(s) + structure entries inserted before the trailing pub_knob retail scale. Prints each folder sha (mkvariant.folder_sha).

  .venv/bin/python public_top5/analysis/supply_chain/r6_build.py r6_sup_mid r7_retpost_onA r7_retpost_alone
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import folder_sha  # noqa: E402

R5 = Path('models/release/top5/R5/supply_chain')
OUT = Path('models/release/top5/cand6/supply_chain')
AN = Path('public_top5/analysis/supply_chain')
CAP = json.loads((R5 / 'model.json').read_text())['structure'][0]['cap']
HDR = {"sc_sup_mid": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R6 lane: sc_sup_mid (supplier run-down and refill under a sustained mid-receiving load) ----\n",
       "sc_ret_post": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R6 lane: sc_ret_post (post-load retail stock balance: shipments in, demand out) ----\n"}
SRC = {"sc_sup_mid": 'r6_supmid_layer.py', "sc_ret_post": 'r5_ret_layer.py'}
SM = {"kind": "sc_sup_mid", "cap": CAP, "O_MIN": 35.0, "R_LO": 0.6, "R_HI": 1.2, "K_D": 0.25, "O0": 30.0, "D_MAX": 12.0,
      "FLOOR": 20.0, "G": 12.0, "TOP": 345.0, "H": 4, "RET": [48.0, 48.0, 30.0], "P_R": 11.6}
RP = {"kind": "sc_ret_post", "D": 27.7, "W": 1.0}
A = OUT / 'r6_sup_mid'
COPY = {"r7_retpost_alone": Path('models/release/top5/cand5/supply_chain/r6_ret_post_onA')}   # = ret_post on R5, byte copy
CANDS = {"r6_sup_mid": (R5, [SM]), "r7_retpost_onA": (A, [RP])}


def layer_code(kind):
    src = (AN / SRC[kind]).read_text()
    body = src.split('"""', 2)[2].lstrip('\n')                  # drop the module docstring, keep its text as comments
    doc = src.split('"""', 2)[1]
    return HDR[kind] + ''.join('# ' + ln + '\n' for ln in doc.strip().splitlines()) + body


def build(name, base, layers):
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
    out.mkdir(parents=True)
    (out / 'predict.py').write_text(pred)
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    print(name, folder_sha(out))


def copy(name, src):
    out = OUT / name
    if out.exists():
        sys.exit('refusing: %s exists' % out)
    out.mkdir(parents=True)
    for f in ('predict.py', 'model.json'):
        shutil.copyfile(src / f, out / f)
        (out / f).chmod(0o644)
    print(name, folder_sha(out), '(byte copy of %s, sha %s)' % (src, folder_sha(src)))


if __name__ == '__main__':
    for name in sys.argv[1:]:
        if name in COPY:
            copy(name, COPY[name])
        else:
            build(name, *CANDS[name])
