"""R6/R7 traffic candidates (new folders only under models/release/top5/cand6/traffic/).
  A  r6_relax_sf      = R5 + traffic_hold_relax (R4 layer source, verbatim from r4_relax_layer.py; last structure entry),
                        parts speed_load + flow_load (transit lag 10 + relaxation into TR-S1 / demand_flow steady states
                        for s < 25 of TR-S1-qualifying holds).
  A' r6_relax_sfd     = same with the 'drain' part (ramp == 0 run right after a qualifying step -> flow 0 after lag 11,
                        speed -> v_empty after lag 12).
  B  r7_k15_onA       = r6_relax_sf with settle length K = 15 in traffic_demand_flow + traffic_speed_load_ovg (relax keeps 25).
  B  r7_k15_alone     = cand5/r6_k15_onA (R5 + K = 15), byte-identical copy under an r7_ name.
  B  r7_drain_onA     = r6_relax_sfd (drain part on top of A).
  B  r7_drain_alone   = R5 + traffic_hold_relax with parts ['drain'] only."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R5 = ROOT / 'models/release/top5/R5/traffic'
K15 = ROOT / 'models/release/top5/cand5/traffic/r6_k15_onA'
OUT = ROOT / 'models/release/top5/cand6/traffic'
LAYER = (ROOT / 'public_top5/analysis/traffic/r4_relax_layer.py').read_text()
sys.path.insert(0, str(ROOT / 'public_top5/analysis/traffic'))


def relax_entry(m, parts):
    st = {s['kind']: s for s in m['structure']}
    ovg, gate = st['traffic_speed_load_ovg'], st['traffic_empty_gate']
    e = {k: ovg[k] for k in ('D0', 'D5', 'kappa', 'a', 'b', 'bounds', 'controls', 'ref', 'q2_min', 'q2_max',
                             'route_guard_frac', 'ov_win', 'ov_q2', 'v_lo', 'v_hi')}
    e.update(K=25, kind='traffic_hold_relax', enabled=True,
             v_empty={'a': gate['v_fresh']['a'], 'b': gate['v_fresh']['b']},
             lag_v=5, tau_v=6.0, lag_v0=5, tau_r=3.3, lag_f=10, tau_f=1.0, lag_vd=12, tau_vd=3.0, lag_fd=11, tau_fd=2.0,
             parts=list(parts),
             note='R6: transit-lag relaxation between modelled steady states (R4 traffic_hold_relax, never submitted), '
                  'parts ' + '+'.join(parts))
    return e


def build(src, name, edit=None, add_layer=False):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists; refusing to overwrite')
    d.mkdir(parents=True)
    src_py = (src / 'predict.py').read_text()
    if add_layer:
        assert "_LAYERS['traffic_hold_relax']" not in src_py
        src_py = src_py.rstrip('\n') + '\n\n\n' + LAYER
    (d / 'predict.py').write_text(src_py)
    if edit is None:
        shutil.copyfile(src / 'model.json', d / 'model.json')
    else:
        m = json.loads((src / 'model.json').read_text())
        edit(m)
        (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')
    return d


def add(parts):
    def ed(m):
        m['structure'].append(relax_entry(m, parts))
    return ed


def k15(m):
    hit = 0
    for s in m['structure']:
        if s.get('kind') in ('traffic_demand_flow', 'traffic_speed_load_ovg'):
            s['K'] = 15
            hit += 1
    assert hit == 2, hit


if __name__ == '__main__':
    a = build(R5, 'r6_relax_sf', add(['speed_load', 'flow_load']), add_layer=True)
    build(R5, 'r6_relax_sfd', add(['speed_load', 'flow_load', 'drain']), add_layer=True)
    build(a, 'r7_k15_onA', k15)
    build(K15, 'r7_k15_alone')
    build(R5, 'r7_drain_alone', add(['drain']), add_layer=True)
