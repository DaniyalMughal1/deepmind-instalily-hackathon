import sys, time
sys.path.insert(0, 'public_top5/analysis/ad_auction')
from r4_conv_model import *
variant = sys.argv[1]; start = sys.argv[2] if len(sys.argv) > 2 else None
D = prep_data('obs'); DP = prep_data('pred')
fixed = {}
if variant == 'noC': fixed = {'kc': 0.0, 'tc': 70.0}
if variant == 'bounded':
    pass
th0 = np.load(start) if start else TH0
t0 = time.time()
th, res = fit(DP, th0=th0, fixed=fixed, sel=EARLY, nfev=300)
print(variant, 'time', round(time.time() - t0, 1), res.status, res.nfev)
report(th, D, variant + ' PREDfit-early eval obs')
report(th, DP, variant + ' PREDfit-early eval PRED')
np.save(f'/private/tmp/claude-501/-Users-daniyalmughal-instalily-hackathon/da3574bb-ca58-4a50-a286-443c0522ae22/scratchpad/theta_gm2p_{variant}.npy', th)
