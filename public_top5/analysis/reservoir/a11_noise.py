import sys; sys.path.insert(0,'public_top5/analysis/reservoir')
from rlib import *
# noise estimate: sd of (e - smooth(e)) scaled
for o,w in [('level',15),('quality',15),('inflow',5),('outflow',5)]:
    R=[]
    for r in runs:
        e=pred(BASE,r)[o]-r['y'][o]; R.append(e-smooth_err(e,w))
    R=np.concatenate(R); print(o,'hf resid sd %.5f -> noise sd est %.5f  (sigma %.4f)'%(R.std(), R.std()/np.sqrt(1-1/w), sig[o]))
q0=BASE['obs']['quality']['intercept']
print('quality shift curve (vs st1 = base+0.003): raw vs denoised(w=15) vs denoised(w=31)')
for d in np.arange(0.003,-0.0091,-0.0005):
    m=mod(int_quality=q0+0.003+d)
    a=scores(m,obs=['quality'])['quality']; b=dn_scores(m,obs=['quality'])['quality']; c=dn_scores(m,obs=['quality'],W={'quality':31})['quality']
    print('%+.4f raw %.4f dn15 %.4f dn31 %.4f'%(d,a,b,c))
