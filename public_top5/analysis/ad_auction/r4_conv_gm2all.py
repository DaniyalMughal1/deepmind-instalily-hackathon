import sys, time, json
sys.path.insert(0, 'public_top5/analysis/ad_auction')
from r4_conv_model import *
start = sys.argv[1]; tag = sys.argv[2]
DP = prep_data('pred')
th, res = fit(DP, th0=np.load(start), nfev=400)
out = report(th, DP, tag, quiet=True)
print(tag, res.status, res.nfev, {k: round(float(v), 4) for k, v in out.items()})
print(json.dumps({k: float(v) for k, v in zip(NAMES, th)}))
np.save(f'/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/theta_all_{tag}.npy', th)
