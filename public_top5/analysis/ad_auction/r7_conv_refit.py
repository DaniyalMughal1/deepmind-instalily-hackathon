"""B: refit the conversion funnel on the R5 chain spend (rival-driven), early rows; report early/late."""
import sys, json, time
import os
os.chdir('<repo>')
sys.path.insert(0, 'public_top5/analysis/ad_auction')
from r4_conv_model import *
S = '/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/ad'
m = json.loads(open('models/release/top5/R5/ad_auction/model.json').read())
st = [s for s in m['structure'] if s['kind'] == 'ad_conv_funnel'][0]
cp = st['conv']
th0 = np.array([cp[k] for k in PN] + list(cp['h']), float)
DP = prep_data('pred', folder='models/release/top5/R5/ad_auction')
r0 = report(th0, DP, 'R5 funnel on R5 spend', quiet=True)
print('base', {k: round(float(v), 4) for k, v in r0.items()}, flush=True)
t0 = time.time()
th, res = fit(DP, th0=th0, sel=EARLY, nfev=int(sys.argv[1]) if len(sys.argv) > 1 else 300)
r1 = report(th, DP, 'refit', quiet=True)
print('refit', round(time.time() - t0, 1), res.status, res.nfev, {k: round(float(v), 4) for k, v in r1.items()}, flush=True)
json.dump({k: float(v) for k, v in zip(NAMES, th)}, open(S + '/conv_refit.json', 'w'))
