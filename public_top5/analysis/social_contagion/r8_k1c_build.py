"""R8/R9 builder (social_contagion lane): new layer soc_r8_srcconv appended to R5 predict.py.
  soc_r8_srcconv = soc_r5_ext code path with recruits kept in two onboarding pipelines by source:
    campaign     (sa*L, sb*L, tb*T)            -> conversion k0 + k1c*inc - kE*E   (k1c defaults to k1)
    relationship (WOM, cross-community, T2 WOM, phi re-entry) -> conversion k0 + k1*inc - kE*E
  optional promise-breach credibility Cr (R7 mechanism): Cr += -kc*(ha+hb)*Cr + (1-Cr)/tauC scales campaign recruitment.
  k1c = k1 and kc = 0 reproduce soc_r5_ext exactly.
Folders (new only): models/release/top5/cand8/social_contagion/{r8_k1c, r9_breach_onA, r9_breach_alone}
Usage: r8_k1c_build.py"""
import json
import shutil
from pathlib import Path

BASE = Path('models/release/top5/R5/social_contagion')
OUT = Path('models/release/top5/cand8/social_contagion')
LAYER = Path('public_top5/analysis/social_contagion/r8_srcconv_layer.py.txt').read_text()


def build(name, extra, note):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists')
    d.mkdir(parents=True)
    src = (BASE / 'predict.py').read_text()
    (d / 'predict.py').write_text(src.rstrip('\n') + '\n\n\n' + LAYER.rstrip('\n') + '\n')
    m = json.loads((BASE / 'model.json').read_text())
    st = json.loads(json.dumps(m['structure'][-1]))
    assert st['kind'] == 'soc_r5_ext'
    st['kind'] = 'soc_r8_srcconv'
    st['theta'].update(extra)
    st['note'] = 'PUBLIC_TOP5 soc_r8_srcconv ' + json.dumps(extra) + ' | ' + note
    m['structure'].append(st)
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')
    print('built', d, extra)


if __name__ == '__main__':
    import sys
    which = sys.argv[1:] or ['A', 'B_onA', 'B_alone']
    K1C = 0.33825      # fit on E103L t<=1150 only (r8_k1c_only.py); all-row fit 0.33887
    if 'A' in which:
        build('r8_k1c', {'k1c': K1C}, 'campaign recruits incentive sensitivity k1c < k1 (relationship recruits keep k1)')
    if 'B_onA' in which:
        kc, tauC = json.loads(Path(sys.argv[0]).with_name('r9_breach_onA_params.json').read_text()).values()
        build('r9_breach_onA', {'k1c': K1C, 'kc': kc, 'tauC': tauC}, 'A + promise-breach credibility (refit on A)')
    if 'B_alone' in which:
        build('r9_breach_alone', {'kc': 0.00971, 'tauC': 8.92}, 'R5 + promise-breach credibility (cand6 r7_breach_alone params)')
