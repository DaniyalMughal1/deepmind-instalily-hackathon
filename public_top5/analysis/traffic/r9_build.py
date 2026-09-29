"""R8/R9 traffic candidates (new folders only under models/release/top5/cand8/traffic/), all on top5/R7 (public max 0.8055):
  r8_overdrain_fast  = R7 + traffic_over_drain parts ['fast'] (last structure entry)
  r8_overdrain_slowf = R7 + traffic_over_drain parts ['slow'] (flows only: c_flow_s 36, no plateau)
  r9_drainfree_onOD  = r8_overdrain_fast + traffic_drain_free (r8_drainfree_layer.py, same entry as cand7/r8_drainfree_onA)
  r9_slowf_onOD      = R7 + traffic_over_drain parts ['fast', 'slow'] (slow = flows only, c_flow_s 36)
traffic_over_drain: ramp == 0 runs after an OVERLOADED loaded step; the route not over its own green-share capacity at the
last loaded step relaxes to v_empty from drain clock c_on (speed-report filter tau) and its flow is 0 from clock c_flow."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R7 = ROOT / 'models/release/top5/R7/traffic'
OUT = ROOT / 'models/release/top5/cand8/traffic'
OD_SRC = (ROOT / 'public_top5/analysis/traffic/r9_overdrain_layer.py').read_text()
DF_SRC = (ROOT / 'public_top5/analysis/traffic/r8_drainfree_layer.py').read_text()


def od_entry(m, parts):
    st = {s['kind']: s for s in m['structure']}
    ovg, gate = st['traffic_speed_load_ovg'], st['traffic_empty_gate']
    e = {k: ovg[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi')}
    e.update(kind='traffic_over_drain', enabled=True, v_empty={'a': gate['v_fresh']['a'], 'b': gate['v_fresh']['b']},
             g_ref=0.5, c_on=24.0, c_flow=23.0, tau=4.0, c_flow_s=36.0, p_s=None, c_on_s=1e9, parts=list(parts),
             note='R8/R9: ramp == 0 runs after an overloaded load; fast route (q/2 <= kappa share at the last loaded step) '
                  'relaxes to v_empty from drain clock 24 (tau 4), flow 0 from clock 23; slow route (optional) flow 0 '
                  'from clock 36')
    return e


def df_entry(m):
    st = {s['kind']: s for s in m['structure']}
    ovg, gate = st['traffic_speed_load_ovg'], st['traffic_empty_gate']
    e = {k: ovg[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi', 'q2_min', 'q2_max',
                             'route_guard_frac', 'ov_win')}
    e.update(kind='traffic_drain_free', enabled=True, v_empty={'a': gate['v_fresh']['a'], 'b': gate['v_fresh']['b']},
             lag_vd=12, tau_vd=3.0, lag_fd=11, tau_fd=2.0, skip_q=True, min_so=0,
             note='R8: free-flow drain (v_empty, flows 0) for ramp == 0 runs after loaded non-overloaded steps that are '
                  'not TR-S1-qualifying (light loads, loads < ov_win steps after an overload, kappa guard band)')
    return e


def build(name, layers):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists; refusing to overwrite')
    py = (R7 / 'predict.py').read_text().rstrip('\n')
    m = json.loads((R7 / 'model.json').read_text())
    for key, src, entry in layers:
        assert f"_LAYERS['{key}']" not in py
        py += '\n\n\n' + src.rstrip('\n')
        m['structure'].append(entry(m))
    d.mkdir(parents=True)
    (d / 'predict.py').write_text(py + '\n')
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    which = sys.argv[1:] or ['r8_overdrain_fast', 'r8_overdrain_slowf', 'r9_drainfree_onOD', 'r9_slowf_onOD']
    OD_FAST = ('traffic_over_drain', OD_SRC, lambda m: od_entry(m, ['fast']))
    OD_SLOW = ('traffic_over_drain', OD_SRC, lambda m: od_entry(m, ['slow']))
    OD_BOTH = ('traffic_over_drain', OD_SRC, lambda m: od_entry(m, ['fast', 'slow']))
    DF = ('traffic_drain_free', DF_SRC, df_entry)
    spec = {'r8_overdrain_fast': [OD_FAST], 'r8_overdrain_slowf': [OD_SLOW], 'r9_drainfree_onOD': [OD_FAST, DF],
            'r9_slowf_onOD': [OD_BOTH]}
    for w in which:
        build(w, spec[w])
        print('built', w)
