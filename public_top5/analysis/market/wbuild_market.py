"""PUBLIC_TOP5 Wednesday market lane: build the W1/W2 price-lead candidates from the R8 public-max folder (writes only
new folders under models/release/top5/candW/market/ plus a metadata file next to this script; never touches R8).

  w1_lead_k30         R8 with market_price_lead_r8 gain k 0.15 -> 0.30 (tau 150, t0 100; model.json only). Public k-curve
                      k0 0.7049 / k0.15 0.7093 / k0.5 0.7082 -> parabola vertex k 0.301 (0.7108).
  w2_leadtilt_onA     lead entry replaced by market_price_lead_asym_r9 k_up 0.40 / k_dn 0.20 (mean-preserving tilt around A's
                      0.30; k_up applies where p > EMA150(p), i.e. recoveries, k_dn where p < EMA150(p), sell-offs).
  w2_leadtilt_alone   the same layer on R8 with k_up 0.30 / k_dn 0.15 (R8's down-side gain kept, only the up side raised to A's
                      level; decomposes A if A loses).
Layer source = market_price_lead_asym_r9 from r9_build_lead.py (k_up == k_dn is exactly market_price_lead_r8).
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'public_top5/tools')); sys.path.insert(0, str(Path(__file__).parent))
from mkvariant import folder_sha
from r9_build_lead import LAYER, lead_index
BASE = ROOT / 'models/release/top5/R8/market'
OUT = ROOT / 'models/release/top5/candW/market'


def write(name, model, code):
    dst = OUT / name
    assert not dst.exists(), dst
    dst.mkdir(parents=True)
    (dst / 'predict.py').write_text(code)
    (dst / 'model.json').write_text(json.dumps(model))
    for p in dst.iterdir():
        p.chmod(0o644)
    return {'out': str(dst.relative_to(ROOT)), 'sha': folder_sha(dst)}


def main():
    code = (BASE / 'predict.py').read_text()
    base = json.loads((BASE / 'model.json').read_text())
    i = lead_index(base)
    meta = {'base': str(BASE.relative_to(ROOT)), 'base_sha': folder_sha(BASE), 'built': []}
    m = json.loads(json.dumps(base))
    m['structure'][i]['k'] = 0.30
    m['structure'][i]['note'] = ('W1 price lead gain 0.15 -> 0.30 (tau 150, t0 100): vertex of the public k-curve k0 0.7049 / '
                                 'k0.15 0.7093 / k0.5 0.7082; local sigma-6.5 price +0.0002 vs k0.15 (W1 +0.057, P1 -0.004)')
    meta['built'].append(dict(write('w1_lead_k30', m, code), set={'structure.%d.k' % i: [0.15, 0.30]}))
    assert 'market_price_lead_asym_r9' not in code
    code2 = code.rstrip('\n') + '\n' + LAYER
    for name, ku, kd, note in (
        ('w2_leadtilt_onA', 0.40, 0.20, 'W2 asymmetric lead on A (k 0.30): k_up 0.40 where p > EMA150(p), k_dn 0.20 where p < EMA150(p), '
                                        't > 100; local sigma-6.5 price +0.0035 vs A (L101-800 -0.002, L801-1150 +0.010, W1 +0.024, P1 +0.005)'),
        ('w2_leadtilt_alone', 0.30, 0.15, 'W2 asymmetric lead on R8 (k 0.15): k_up 0.30 where p > EMA150(p), k_dn 0.15 kept where '
                                          'p < EMA150(p), t > 100; local sigma-6.5 price +0.0022 vs R8 (L101-800 -0.006, W1 +0.057)')):
        m = json.loads(json.dumps(base))
        old = m['structure'][i]
        m['structure'][i] = {'kind': 'market_price_lead_asym_r9', 't0': old['t0'], 'tau': old['tau'], 'k_up': ku, 'k_dn': kd,
                             'lo': old['lo'], 'hi': old['hi'], 'note': note}
        meta['built'].append(dict(write(name, m, code2), k_up=ku, k_dn=kd))
    (Path(__file__).parent / 'wbuild_market_meta.json').write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))


if __name__ == '__main__':
    main()
