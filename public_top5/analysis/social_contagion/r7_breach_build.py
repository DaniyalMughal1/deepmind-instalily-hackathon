"""Build R7 social_contagion breach-credibility candidates. Layer 'soc_r7_breach' = the soc_r5_ext code path (same
simulate, same guards) plus credibility Cr (starts 1): Cr += -kc * (ha + hb) * Cr + (1 - Cr) / tauC, where ha + hb is
st3's promise-breach churn; campaign recruitment (sa*L, sb*L, tb*T) is scaled by Cr. kc = 0 reproduces soc_r5_ext.
predict.py = base predict.py + the layer; model.json = base + a 'soc_r7_breach' entry (theta = base ext theta + kc, tauC).
Usage: r7_breach_build.py <base_dir> <out_dir> <kc> <tauC>"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
R5 = (ROOT / 'models/release/top5/R5/social_contagion/predict.py').read_text()
i0 = R5.index('def _make_soc_r5_ext():')
i1 = R5.index("_LAYERS['soc_r5_ext'] = _make_soc_r5_ext()")
src = R5[i0:i1]
subs = [
    ('def _make_soc_r5_ext():', 'def _make_soc_r7_breach():'),
    ('        phi = float(th.get("phi", 0.0))\n',
     '        phi = float(th.get("phi", 0.0))\n        kc, rc = float(th.get("kc", 0.0)), 1.0 / float(th.get("tauC", 10.0))\n        Cr = 1.0\n'),
    ('            Ja = fa * (sa * L + wa * Ma + xba * Mb + u * T2 * Ma / 100.0)\n            Jb = fb * (sb * L + wb * Mb + xab * Ma + tb * T + v * T2 * Mb / 100.0)\n',
     '            Ja = fa * (Cr * sa * L + wa * Ma + xba * Mb + u * T2 * Ma / 100.0)\n            Jb = fb * (Cr * sb * L + wb * Mb + xab * Ma + Cr * tb * T + v * T2 * Mb / 100.0)\n'),
    ('            E += (inc - E) * aE\n',
     '            E += (inc - E) * aE\n            Cr += -kc * (ha + hb) * Cr + (1.0 - Cr) * rc\n            Cr = 0.0 if Cr < 0.0 else (1.0 if Cr > 1.0 else Cr)\n'),
    ('("u", "v", "tau2", "g", "T2max", "rho", "tauS", "phi")', '("u", "v", "tau2", "g", "T2max", "rho", "tauS", "phi", "kc", "tauC")'),
    ('            if th.get("tau2", 1.0) <= 0.0 or th.get("tauS", 1.0) <= 0.0:',
     '            if th.get("tau2", 1.0) <= 0.0 or th.get("tauS", 1.0) <= 0.0 or th.get("tauC", 1.0) <= 0.0:'),
]
for a, b in subs:
    assert src.count(a) == 1, a
    src = src.replace(a, b)
HEAD = ('\n\n# ---- soc_r7_breach (PUBLIC_TOP5 R7 candidate): the soc_r5_ext code path plus promise-breach credibility.\n'
        '#   Credibility Cr (starts at 1) is eroded by promise-breach churn (members leaving because the offered incentive fell\n'
        '#   below their promised level): Cr += -kc * breach * Cr + (1 - Cr) / tauC. Campaign recruitment (local seeding and\n'
        '#   the bridge tie channel) is scaled by Cr. kc = 0 reproduces soc_r5_ext. Applied after the incumbent layers; any\n'
        '#   failure or non-finite value leaves the incumbent output in place.\n')
LAYER = HEAD + src + "_LAYERS['soc_r7_breach'] = _make_soc_r7_breach()\n"

if __name__ == '__main__':
    base, out, kc, tauC = Path(sys.argv[1]), Path(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4])
    assert out.name.startswith(('r6_', 'r7_')) and not out.exists()
    pred = (ROOT / base / 'predict.py').read_text()
    assert 'soc_r7_breach' not in pred
    m = json.loads((ROOT / base / 'model.json').read_text())
    ext = [s for s in m['structure'] if s['kind'] == 'soc_r5_ext'][-1]
    entry = json.loads(json.dumps(ext))
    entry['kind'] = 'soc_r7_breach'
    entry['theta'].update(kc=kc, tauC=tauC)
    entry['note'] = 'PUBLIC_TOP5 soc_r7_breach ' + json.dumps({'kc': kc, 'tauC': tauC})
    m['structure'].append(entry)
    (ROOT / out).mkdir(parents=True)
    (ROOT / out / 'predict.py').write_text(pred.rstrip('\n') + '\n' + LAYER)
    (ROOT / out / 'model.json').write_text(json.dumps(m))
    print('built', out)
