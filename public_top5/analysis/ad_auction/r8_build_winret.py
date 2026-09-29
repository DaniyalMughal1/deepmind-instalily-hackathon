"""Build r8 win-return candidate: base predict.py + ad_win_r8_return layer source; structure entry appended last.
  python r8_build_winret.py <base_folder> <out_folder>"""
import json, sys
from pathlib import Path
base, out = Path(sys.argv[1]), Path(sys.argv[2])
SRC = Path(__file__).with_name('r8_winret_layer_src.py').read_text()
assert not out.exists()
src = (base / 'predict.py').read_text()
assert "_LAYERS['ad_win_r8_return']" not in src
m = json.loads((base / 'model.json').read_text())
m['structure'].append({'kind': 'ad_win_r8_return', 'ref': {'bid': 1.5, 'budget_cap': 20.0, 'targeting_breadth': 0.55}, 'tol': 1e-6,
                       'w0': 0.264, 'a': 0.10, 'tau_in': 2.0, 'tau_out': 8.0, 'pace': 0.98,
                       'note': 'PUBLIC_TOP5 R8: reference-row win lifted by a*X after unpaced high-win holds (rival capital returns over ~8 steps); win_rate only'})
out.mkdir(parents=True)
(out / 'predict.py').write_text(src.rstrip('\n') + '\n' + SRC)
(out / 'model.json').write_text(json.dumps(m))
