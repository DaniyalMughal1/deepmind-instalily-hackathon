"""W1/W2 traffic builds (JSON-only edits; predict.py byte-identical to the base).
A  = slow-route drain plateau after OVERLOADED loads: traffic_over_drain parts ['fast', 'slow'], p_s, c_on_s, c_flow_s.
B  = route-b plateau in drains after NON-overloaded loads: traffic_hold_relax (and traffic_drain_free if present)
     v_empty.b 48.891 -> PB 47.9 (local in-sample optimum 48.0-48.3; events E103L t421 47.6, t772 47.05, t1051 48.3; route a stays 48.9)."""
import copy
import json
import shutil
import sys
from pathlib import Path

R9 = Path('models/release/top5/R9/traffic')
R10T = Path('models/release/top5/R10t/traffic')
OUT = Path('models/release/top5/candW/traffic')
P_S, C_ON_S, C_FLOW_S = 46.3, 33.0, 34.0
PB = 47.9


def edit_A(m):
    for e in m['structure']:
        if e['kind'] == 'traffic_over_drain':
            e['parts'] = ['fast', 'slow']
            e['p_s'] = P_S
            e['c_on_s'] = C_ON_S
            e['c_flow_s'] = C_FLOW_S
            e['note'] = (e.get('note', '') + f' | W1: slow route (over capacity at the last loaded step) flow 0 from drain '
                         f'clock {C_FLOW_S:g}, speed -> plateau {P_S:g} from clock {C_ON_S:g} (tau {e["tau"]:g}); '
                         'local plateaus 42.2 / ~46.0 / 46.4 / ~48.5')
            return m
    raise SystemExit('no over_drain')


def edit_B(m):
    n = 0
    for e in m['structure']:
        if e['kind'] in ('traffic_hold_relax', 'traffic_drain_free'):
            e['v_empty'] = dict(e['v_empty'], b=PB)
            e['note'] = e.get('note', '') + f' | W2: route-b drain plateau v_empty.b {PB:g} (E103L 47.0-48.3 in 3/3)'
            n += 1
    assert n >= 1
    return m


def build(base, name, edits):
    out = OUT / name
    if out.exists():
        raise SystemExit(f'{out} exists')
    out.mkdir(parents=True)
    shutil.copyfile(base / 'predict.py', out / 'predict.py')
    m = json.load(open(base / 'model.json'))
    for f in edits:
        m = f(copy.deepcopy(m))
    (out / 'model.json').write_text(json.dumps(m, indent=1))
    print('built', out)


if __name__ == '__main__':
    which = sys.argv[1:]
    specs = {
        'w1_slowplat': (R9, [edit_A]),
        'w1_slowplat_onR10t': (R10T, [edit_A]),
        'w2_bplat_onA': (R9, [edit_A, edit_B]),
        'w2_bplat_alone': (R9, [edit_B]),
        'w2_bplat_onA_onR10t': (R10T, [edit_A, edit_B]),
        'w2_bplat_alone_onR10t': (R10T, [edit_B]),
    }
    for k in (which or specs):
        build(*specs[k][:1], k, specs[k][1]) if False else build(specs[k][0], k, specs[k][1])
