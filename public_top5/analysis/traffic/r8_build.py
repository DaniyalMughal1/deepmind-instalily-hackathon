"""R8 follow-up B candidates (new folders only under models/release/top5/cand7/traffic/):
  r8_drainfree_onA   = A (cand6/r6_relax_sfd) + traffic_drain_free (r8_drainfree_layer.py appended; last structure entry)
  r8_drainfree_alone = top5/R6 (public max) + traffic_drain_free
  r8_overlag_onA     = A + traffic_over_lag (predict.py/model.json byte copies of cand6/r7_overlag_onA, which is A + over_lag)
  r8_overlag_alone   = top5/R6 + traffic_over_lag (same layer source and entry as cand6/r7_overlag_onA)
traffic_drain_free (skip_q = true): ramp == 0 runs right after a loaded, non-overloaded step that is not TR-S1-qualifying
relax to the empty-network speed v_empty (lag 12, tau 3) with flows to 0 (lag 11, tau 2), exactly the law A's 'drain'
part applies after TR-S1-qualifying steps."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R6 = ROOT / 'models/release/top5/R6/traffic'
A = ROOT / 'models/release/top5/cand6/traffic/r6_relax_sfd'
OL_A = ROOT / 'models/release/top5/cand6/traffic/r7_overlag_onA'
OUT = ROOT / 'models/release/top5/cand7/traffic'
DF_SRC = (ROOT / 'public_top5/analysis/traffic/r8_drainfree_layer.py').read_text()
OL_SRC = (ROOT / 'public_top5/analysis/traffic/r7_overlag_layer.py').read_text()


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


def ol_entry(m):
    ovg = [s for s in m['structure'] if s['kind'] == 'traffic_speed_load_ovg'][0]
    e = {k: ovg[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi')}
    e.update(kind='traffic_over_lag', enabled=True, K=25, lag_flow=6, tau_flow=4.0, lag_speed=3, tau_speed=15.0,
             parts=['flow', 'speed'],
             note='R7: loaded-network transit lag into overloaded holds (relax from the step before toward the chain '
                  'value at step K of the hold)')
    return e


def build(src, name, key, layer_src, entry):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists; refusing to overwrite')
    py = (src / 'predict.py').read_text()
    assert f"_LAYERS['{key}']" not in py
    m = json.loads((src / 'model.json').read_text())
    m['structure'].append(entry(m))
    d.mkdir(parents=True)
    (d / 'predict.py').write_text(py.rstrip('\n') + '\n\n\n' + layer_src)
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')


def copy(src, name):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists; refusing to overwrite')
    d.mkdir(parents=True)
    for f in ('predict.py', 'model.json'):
        shutil.copyfile(src / f, d / f)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    build(A, 'r8_drainfree_onA', 'traffic_drain_free', DF_SRC, df_entry)
    build(R6, 'r8_drainfree_alone', 'traffic_drain_free', DF_SRC, df_entry)
    copy(OL_A, 'r8_overlag_onA')
    build(R6, 'r8_overlag_alone', 'traffic_over_lag', OL_SRC, ol_entry)
