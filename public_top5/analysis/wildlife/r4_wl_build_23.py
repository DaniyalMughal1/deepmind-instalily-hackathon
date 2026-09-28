"""Build R4 wildlife candidates 2 and 3 on the R3 public-max base (parameter edits only; predict.py unchanged):
  r4_pred_law2    wl_pred_law entry: tau_c 6/40 -> 10/25, tau_s 10/40 -> 15/30, coefficients refit (r4_wl_law2_coef.json)
  r4_prey_noknife wildlife_gated_qh entry: gmax -> -1000 (knife-edge band |q - gmax| < 0.2 no longer keeps the incumbent)"""
import sys, json
from pathlib import Path
sys.path.insert(0, 'public_top5/tools')
import mkvariant as mk
ROOT = Path('.').resolve()
base = ROOT / 'models/release/top5/R3/wildlife'
C = ROOT / 'models/release/top5/cand4/wildlife'
def build(name, edit):
    out = C / name
    mk.copy_model(base, out)
    for p in out.rglob('*'):
        if p.is_file():
            p.chmod(0o644)
    m = json.loads((out / 'model.json').read_text())
    edit(m)
    (out / 'model.json').write_text(json.dumps(m))
    sys.stdout.write('%s %s\n' % (out.relative_to(ROOT), mk.folder_sha(out)))
law2 = json.loads((ROOT / 'public_top5/analysis/wildlife/r4_wl_law2_coef.json').read_text())
def e_law2(m):
    st = m['structure'][-1]
    assert st['kind'] == 'wl_pred_law'
    st['tau_c'], st['tau_s'], st['coef'] = law2['tau_c'], law2['tau_s'], law2['coef']
    st['fit'] = ('R4 retune: tau_c 10/25, tau_s 15/30 (nested block-CV selection over tau grid, sigma 0.28: 0.8902 -> 0.8966); '
                 'lstsq on observed prey, E103L t=150..1350 + P1 t=150..350 (n=1402)')
def e_noknife(m):
    st = m['structure'][2]
    assert st['kind'] == 'wildlife_gated_qh'
    st['gmax'] = {'prey_north': -1000.0, 'prey_south': -1000.0}
if len(sys.argv) < 2 or 'law2' in sys.argv[1:]:
    build('r4_pred_law2', e_law2)
if len(sys.argv) < 2 or 'noknife' in sys.argv[1:]:
    build('r4_prey_noknife', e_noknife)
