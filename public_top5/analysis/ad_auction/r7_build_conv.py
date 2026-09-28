"""Build r7 funnel-refit candidate: copy base folder, set ad_conv_funnel conv params from conv_refit.json."""
import json, sys, shutil
from pathlib import Path
base, out, parf = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
assert not out.exists()
m = json.loads((base / 'model.json').read_text())
th = json.loads(parf.read_text())
st = [s for s in m['structure'] if s['kind'] == 'ad_conv_funnel'][0]
for k in ('e0', 'a', 'u', 'alpha', 'delta', 'F', 'b', 'hs', 'bp', 'kc', 'tc'):
    st['conv'][k] = float(th[k])
st['conv']['h'] = [float(th['h%d' % k]) for k in st['knots']]
st['note'] = 'PUBLIC_TOP5 R7: funnel parameters refit on the R5 chain spend (rival-driven reach law), t <= 1150 rows; conversions only'
out.mkdir(parents=True)
shutil.copyfile(base / 'predict.py', out / 'predict.py')
(out / 'model.json').write_text(json.dumps(m))
