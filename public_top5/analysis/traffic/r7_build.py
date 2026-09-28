"""R7 follow-up B (new folders only under models/release/top5/cand6/traffic/):
  r7_overlag_onA   = r6_relax_sfd (A) + traffic_over_lag (r7_overlag_layer.py source appended; last structure entry)
  r7_overlag_alone = R5 + traffic_over_lag
traffic_over_lag: overloaded holds that start on a loaded network (ramp > 0 the step before) relax from the chain's
value at the step before toward the chain's own value at step K = 25 of the hold (the starve / TR-S1 settled law),
flows lag 6 tau 4, speeds lag 3 tau 15."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R5 = ROOT / 'models/release/top5/R5/traffic'
A = ROOT / 'models/release/top5/cand6/traffic/r6_relax_sfd'
OUT = ROOT / 'models/release/top5/cand6/traffic'
LAYER = (ROOT / 'public_top5/analysis/traffic/r7_overlag_layer.py').read_text()


def build(src, name):
    d = OUT / name
    if d.exists():
        raise SystemExit(f'{d} exists; refusing to overwrite')
    py = (src / 'predict.py').read_text()
    assert "_LAYERS['traffic_over_lag']" not in py
    m = json.loads((src / 'model.json').read_text())
    ovg = [s for s in m['structure'] if s['kind'] == 'traffic_speed_load_ovg'][0]
    e = {k: ovg[k] for k in ('D0', 'D5', 'kappa', 'bounds', 'controls', 'ref', 'ov_q2', 'v_lo', 'v_hi')}
    e.update(kind='traffic_over_lag', enabled=True, K=25, lag_flow=6, tau_flow=4.0, lag_speed=3, tau_speed=15.0,
             parts=['flow', 'speed'],
             note='R7: loaded-network transit lag into overloaded holds (relax from the step before toward the chain '
                  'value at step K of the hold)')
    m['structure'].append(e)
    d.mkdir(parents=True)
    (d / 'predict.py').write_text(py.rstrip('\n') + '\n\n\n' + LAYER)
    (d / 'model.json').write_text(json.dumps(m, indent=1) + '\n')


if __name__ == '__main__':
    build(A, 'r7_overlag_onA')
    build(R5, 'r7_overlag_alone')
