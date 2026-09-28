"""Build R5/R6 social_contagion candidates on the public-max base (models/release/best_public/social_contagion):
predict.py = base predict.py + r5_ext_layer.py.txt; model.json = base + a 'soc_r5_ext' structure entry whose theta is st3's
theta plus the extension keys. Usage: r5_build.py <out_dir> <json theta extension> [<base_dir>]"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
out = ROOT / sys.argv[1]
ext = json.loads(sys.argv[2])
base = ROOT / (sys.argv[3] if len(sys.argv) > 3 else 'models/release/best_public/social_contagion')
assert not out.exists(), out
out.mkdir(parents=True)
src = (base / 'predict.py').read_text()
layer = (ROOT / 'public_top5/analysis/social_contagion/r5_ext_layer.py.txt').read_text()
if "_LAYERS['soc_r5_ext']" not in src:
    src = src.rstrip('\n') + '\n' + layer
(out / 'predict.py').write_text(src)
m = json.loads((base / 'model.json').read_text())
st = m['structure'] if isinstance(m['structure'], list) else [m['structure']]
inc = [e for e in st if e['kind'] == 'social_contagion_compartments'][0]
prev = [e for e in st if e['kind'] == 'soc_r5_ext']
if prev:
    prev[0]['theta'].update(ext)
    prev[0]['note'] = prev[0].get('note', '') + ' | ' + sys.argv[2]
else:
    e = {k: v for k, v in inc.items() if k not in ('cost', 'n_rows')}
    e['kind'] = 'soc_r5_ext'
    e['theta'] = dict(inc['theta'], **ext)
    e['note'] = 'PUBLIC_TOP5 soc_r5_ext ' + sys.argv[2]
    st = st + [e]
m['structure'] = st
(out / 'model.json').write_text(json.dumps(m))
