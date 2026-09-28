"""Build R5/R6 ad_auction candidates under models/release/top5/cand5/ad_auction/ (never modifies a base).

  python public_top5/analysis/ad_auction/r5_build.py rivalspend <base> <out>      # insert ad_win_rival before the reach law
  python public_top5/analysis/ad_auction/r5_build.py reachrefit <base> <out> <par.json>   # new spend-law params

rivalspend: appends the ad_win_rival layer source (cand4 r4_ad_winrival, verbatim) to predict.py if missing and inserts
its structure entry (cand4 params) right before ad_auction_reach, so the reach law (spend) and the conversion funnel
(driven by the final spend) run on the rival-pressure win instead of the modal win.
gamma: sets the ad_pacing_throttle exponent (python r5_build.py gamma <base> <out> 0.8).
reachrefit: replaces the ad_auction_reach entry's par (spend law only; throttle/funnel/rival keep their frozen replicas)."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RIV = ROOT / 'models/release/top5/cand4/ad_auction/r4_ad_winrival'
START = '# ---- ad_win_rival (PUBLIC_TOP5 R4 candidate)'
END = "_LAYERS['ad_win_rival'] = _make_ad_win_rival()\n"


def main():
    what, base, out = sys.argv[1], ROOT / sys.argv[2], ROOT / sys.argv[3]
    assert out.parts[-3:-1] == ('cand5', 'ad_auction') and out.name.startswith(('r5_', 'r6_')) and not out.exists()
    out.mkdir(parents=True)
    src = (base / 'predict.py').read_text()
    m = json.loads((base / 'model.json').read_text())
    kinds = [s['kind'] for s in m['structure']]
    if what == 'rivalspend':
        rsrc = (RIV / 'predict.py').read_text()
        i, j = rsrc.index(START), rsrc.index(END) + len(END)
        if "_LAYERS['ad_win_rival']" not in src:
            src = src.rstrip('\n') + '\n\n\n' + rsrc[i:j]
        entry = [s for s in json.loads((RIV / 'model.json').read_text())['structure'] if s['kind'] == 'ad_win_rival'][0]
        entry = dict(entry)
        entry['note'] = ('PUBLIC_TOP5 R5: win from per-audience rival pressure, placed before the reach law so spend and '
                         'the conversion funnel are driven by it; paced afterwards by the frozen throttle')
        m['structure'].insert(kinds.index('ad_auction_reach'), entry)
    elif what == 'reachrefit':
        par = json.loads(Path(sys.argv[4]).read_text())
        st = m['structure'][kinds.index('ad_auction_reach')]
        st['par'] = {k: float(par[k]) for k in ('c', 'g', 'beta', 'kappa', 'tau')}
        st['note'] = 'PUBLIC_TOP5 R6: spend law refit with the rival win as driver (t <= 1150 rows)'
    elif what == 'gamma':
        st = m['structure'][kinds.index('ad_pacing_throttle')]
        st['gamma'] = float(sys.argv[4])
        st['note'] = 'PUBLIC_TOP5 R6: budget pacing throttle on win_rate, win*f**%s' % sys.argv[4]
    else:
        raise SystemExit('unknown ' + what)
    (out / 'predict.py').write_text(src)
    (out / 'model.json').write_text(json.dumps(m))


if __name__ == '__main__':
    main()
