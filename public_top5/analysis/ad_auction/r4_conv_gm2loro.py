import sys, time
sys.path.insert(0, 'public_top5/analysis/ad_auction')
from r4_conv_model import *
hold = sys.argv[1].split(',')
start = sys.argv[2]
DP = prep_data('pred')
th0 = np.load(start)
sel = lambda r: (np.zeros(r['T'], bool) if r['exp'] in hold else EARLY(r))
th, res = fit(DP, th0=th0, sel=sel, nfev=300)
print('holdout', hold, res.status, res.nfev)
out = report(th, DP, 'LORO PRED', quiet=True)
print({k: round(float(v), 4) for k, v in out.items()})
