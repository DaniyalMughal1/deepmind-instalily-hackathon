"""R7/R8 builder: supply_chain candidate folders under models/release/top5/cand7/supply_chain/ (new folders only; refuses
to overwrite). Each = byte copy of a base folder + appended layer source(s) + structure entries inserted before a named
layer (default: the trailing pub_knob retail scale). Prints each folder sha (mkvariant.folder_sha).
  PYTHONDONTWRITEBYTECODE=1 .venv/bin/python public_top5/analysis/supply_chain/r7_build.py <name> [...]
R7 pick A = the pre-built models/release/top5/cand6/supply_chain/r7_retpost_alone (R5 + sc_ret_post), not rebuilt here.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import folder_sha  # noqa: E402

R5 = Path('models/release/top5/R5/supply_chain')
A = Path('models/release/top5/cand6/supply_chain/r7_retpost_alone')
OUT = Path('models/release/top5/cand7/supply_chain')
AN = Path('public_top5/analysis/supply_chain')
HDR = {"sc_ship_burst": "\n\n# ---- PUBLIC_TOP5_PUSH supply_chain R8 lane: sc_ship_burst (post-load backlog discharge after low-receiving loads) ----\n"}
SRC = {"sc_ship_burst": 'r7_burst_layer.py'}
BURST = {"kind": "sc_ship_burst", "PROFILE": [29.0] * 4 + [55.0] * 6 + [40.0] * 2 + [19.0] * 10 + [13.0] * 12,
         "R_LOAD": 0.6, "R_POST": 1.2, "O_MIN": 35.0, "L_MIN": 10, "L_MAX": 40}
CANDS = {"r8_burst_onA": (A, [BURST], "sc_ret_post"), "r8_burst_alone": (R5, [BURST], "pub_knob")}


def layer_code(kind):
    src = (AN / SRC[kind]).read_text()
    body = src.split('"""', 2)[2].lstrip('\n')
    doc = src.split('"""', 2)[1]
    return HDR[kind] + ''.join('# ' + ln + '\n' for ln in doc.strip().splitlines()) + body + \
        '\n\n_LAYERS["%s"] = _make_%s()\n' % (kind, kind)


def build(name, base, layers, before):
    out = OUT / name
    if out.exists():
        sys.exit('refusing: %s exists' % out)
    base = Path(base)
    pred = (base / 'predict.py').read_text()
    model = json.loads((base / 'model.json').read_text())
    chain = model['structure']
    i = [L['kind'] for L in chain].index(before)
    for L in layers:
        assert ('_LAYERS["%s"]' % L['kind']) not in pred
        pred += layer_code(L['kind'])
    model['structure'] = chain[:i] + [dict(L) for L in layers] + chain[i:]
    out.mkdir(parents=True)
    (out / 'predict.py').write_text(pred)
    (out / 'model.json').write_text(json.dumps(model))
    for p in out.iterdir():
        p.chmod(0o644)
    print(name, [L['kind'] for L in model['structure']], folder_sha(out))


if __name__ == '__main__':
    for name in sys.argv[1:]:
        build(name, *CANDS[name])
