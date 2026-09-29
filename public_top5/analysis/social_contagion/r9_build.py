"""R9 builder (social_contagion lane): new candidate folders on the R8 public-max base (never modifies R8).
  r9_k1c030          JSON only: soc_r8_srcconv campaign-source incentive sensitivity k1c 0.33825 -> 0.30
  r9_kEc037          predict.py = R8 + soc_r9_srcx layer (r9_srcx_layer.py.txt; soc_r8_srcconv + campaign-specific
                     fatigue weight kEc); last structure entry kind soc_r8_srcconv -> soc_r9_srcx with kEc 0.37
                     (k1c stays 0.33825; relationship recruits keep kE 0.3409)
  r9_k1c030_k1w041   JSON only: k1c 0.30 and relationship-source incentive sensitivity k1 0.40423 -> 0.41 (the
                     source split widened on both sides; last layer only, earlier layers keep their own theta)
Folders: models/release/top5/cand9/social_contagion/<name>/ (refuses to overwrite).
Usage: r9_build.py [name ...]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, 'public_top5/tools')
from mkvariant import copy_model, folder_sha  # noqa: E402

BASE = Path('models/release/top5/R8/social_contagion')
OUT = Path('models/release/top5/cand9/social_contagion')
LAYER = Path('public_top5/analysis/social_contagion/r9_srcx_layer.py.txt').read_text()

SPECS = {
    'r9_k1c030': ({'k1c': 0.30}, None,
                  'R8 + campaign-source incentive sensitivity k1c 0.33825 -> 0.30 (public R5->R8 slope; sigma_pub~0.5 local)'),
    'r9_kEc037': ({'kEc': 0.37}, 'soc_r9_srcx',
                  'R8 + campaign-source incentive-fatigue weight kEc 0.37 (relationship recruits keep kE 0.3409)'),
    'r9_k1c030_k1w041': ({'k1c': 0.30, 'k1': 0.41}, None,
                         'R8 + k1c 0.30 and relationship-source k1 0.40423 -> 0.41 (source split widened both sides)'),
}


def build(name):
    upd, kind, note = SPECS[name]
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists')
    copy_model(BASE, d)
    for p in d.rglob('*'):
        if p.is_file():
            p.chmod(0o644)
    m = json.loads((BASE / 'model.json').read_text())
    st = m['structure'][-1]
    assert st['kind'] == 'soc_r8_srcconv'
    if kind:
        src = (BASE / 'predict.py').read_text()
        (d / 'predict.py').write_text(src.rstrip('\n') + '\n\n\n' + LAYER.rstrip('\n') + '\n')
        st['kind'] = kind
    st['theta'].update(upd)
    st['note'] = f'PUBLIC_TOP5 {st["kind"]} ' + json.dumps(upd) + ' | ' + note
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')
    print('built', d, upd, 'kind', st['kind'], 'folder_sha', folder_sha(d)[:16])


if __name__ == '__main__':
    for n in sys.argv[1:] or list(SPECS):
        build(n)
