"""Build models/release/top5/cand4/wildlife/r4_pred_startup = R3 public-max + wl_pred_su (predator reset start-up)."""
import sys, json
from pathlib import Path
sys.path.insert(0, 'public_top5/tools')
import mkvariant as mk
ROOT = Path('.').resolve()
base = ROOT / 'models/release/top5/R3/wildlife'
out = ROOT / 'models/release/top5/cand4/wildlife/r4_pred_startup'
layer = (ROOT / 'public_top5/analysis/wildlife/r4_wl_pred_su_layer.py').read_text()
prm = json.loads((ROOT / 'public_top5/analysis/wildlife/r4_wl_su_params.json').read_text())
mk.copy_model(base, out)
for p in out.rglob('*'):
    if p.is_file():
        p.chmod(0o644)
(out / 'predict.py').write_text((out / 'predict.py').read_text() + layer)
m = json.loads((out / 'model.json').read_text())
lw = m['structure'][-1]
assert lw['kind'] == 'wl_pred_law'
law = {k: lw[k] for k in ('prey_of', 'corridor_bounds', 'tau_c', 'tau_s', 'X0', 'coef', 'lo', 'hi')}
entry = {"kind": "wl_pred_su", "law": law, **prm,
         "fit": "soft_l1 lstsq of (observed predator - R3 law on R3 prey forecast) on all 6 runs t<=150, taper 100..150 in fit; "
                "LOO-by-run sigma 0.28: t<100 .466->.774, t100-150 .862->.933"}
m['structure'].append(entry)
(out / 'model.json').write_text(json.dumps(m))
sys.stdout.write('%s %s\n' % (out.relative_to(ROOT), mk.folder_sha(out)))
