"""Build the ad_spend_r6 candidate: base + stash layers (ref law, pulse law) after ad_auction_reach + gated swap last.
  python build_spend.py <base> <out> <ref_par.json> <pulse_par.json>   (json {"0.0": [c, g, beta, kappa, tau]})"""
import json, sys
from pathlib import Path
base, out = Path(sys.argv[1]), Path(sys.argv[2])
SRC = Path(__file__).with_name('r6_spend_layer_src.py').read_text()
assert not out.exists()
src = (base / 'predict.py').read_text()
assert "_LAYERS['ad_spend_r6_stash']" not in src
m = json.loads((base / 'model.json').read_text())
kinds = [s['kind'] for s in m['structure']]
ir = kinds.index('ad_auction_reach')
PN = ('c', 'g', 'beta', 'kappa', 'tau')
ents = []
for key, f, note in (('ref', sys.argv[3], 'reference-hold spend law (score fit on E103L reference rows t <= 1150)'),
                     ('pulse', sys.argv[4], 'pulse-hold spend law (score fit on E103L pulse rows t <= 1150)')):
    st = json.loads(json.dumps(m['structure'][ir]))
    for k in ('fit_cost', 'n_rows'):
        st.pop(k, None)
    st['kind'] = 'ad_spend_r6_stash'
    st['key'] = key
    st['par'] = dict(zip(PN, map(float, json.loads(Path(f).read_text())['0.0'])))
    st['note'] = 'PUBLIC_TOP5 R6: ' + note
    ents.append(st)
m['structure'][ir + 1:ir + 1] = ents
m['structure'].append({'kind': 'ad_spend_r6_swap', 'tol': 1e-6,
                       'ref': {'bid': 1.5, 'budget_cap': 20.0, 'targeting_breadth': 0.55},
                       'rules': [{'key': 'ref', 'gate': {'bid': [1.5, 1.5], 'budget_cap': [20.0, 20.0], 'targeting_breadth': [0.55, 0.55]}},
                                 {'key': 'pulse', 'gate': {'bid': [3.95, 5.0], 'budget_cap': [76.0, 100.0], 'targeting_breadth': [0.7075, 0.775]}}],
                       'note': 'PUBLIC_TOP5 R6: spend on reference-action rows from the ref law, on pulse-box rows (70-100% of the way to the pulse action per control) from the pulse law; other rows keep the incumbent spend'})
out.mkdir(parents=True)
(out / 'predict.py').write_text(src.rstrip('\n') + '\n' + SRC)
(out / 'model.json').write_text(json.dumps(m))
