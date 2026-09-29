"""W builder (social_contagion lane): JSON-only candidates on the R9b public-max base (k1c 0.30, public 0.6917).
  w1_k1c025        soc_r8_srcconv k1c 0.30 -> 0.25 (third step on the public k1c curve; joint 3-point calibration
                   w_pubcal3.py puts the public truth at k1c ~0.23-0.27)
  w2_womg_onA      A + bridge-WOM stock exponent g 5.58194 -> 3.35 (T2 += s*br^g responds at the common partial
                   bridge outreach levels, br ~0.6; out-of-run P1 / E102B / W2 and W1-late support)
  w2_womg_alone    R9b + g 3.35
Only the last structure entry (soc_r8_srcconv; its output replaces the earlier layers') is edited.
Folders: models/release/top5/candW/social_contagion/<name>/ (refuses to overwrite).  predict.py is a byte copy.
Usage: w_build.py [name ...]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import copy_model, folder_sha  # noqa: E402

BASE = Path('models/release/top5/R9b/social_contagion')
OUT = Path('models/release/top5/candW/social_contagion')
SPECS = {
    'w1_k1c025': ({'k1c': 0.25}, 'R9b + campaign-source incentive sensitivity k1c 0.30 -> 0.25 (3-point public fit)'),
    'w2_womg_onA': ({'k1c': 0.25, 'g': 3.35},
                    'W1 A (k1c 0.25) + bridge-WOM exponent g 5.58 -> 3.35 (WOM stock active at br~0.6)'),
    'w2_womg_alone': ({'g': 3.35}, 'R9b + bridge-WOM exponent g 5.58 -> 3.35 (WOM stock active at br~0.6)'),
}


def build(name):
    upd, note = SPECS[name]
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists')
    copy_model(BASE, d)
    for p in d.rglob('*'):
        if p.is_file():
            p.chmod(0o644)
    m = json.loads((BASE / 'model.json').read_text())
    st = m['structure'][-1]
    assert st['kind'] == 'soc_r8_srcconv' and abs(st['theta']['k1c'] - 0.30) < 1e-12
    st['theta'].update(upd)
    st['note'] = 'PUBLIC_TOP5 soc_r8_srcconv ' + json.dumps(upd) + ' | ' + note
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')
    print('built', d, upd, 'folder_sha', folder_sha(d))


if __name__ == '__main__':
    for n in sys.argv[1:] or list(SPECS):
        build(n)
