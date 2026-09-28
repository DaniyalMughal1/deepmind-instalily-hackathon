"""R5 probe: r5_bridge2_fit 'wom' form with the tie-stock memory tau2 FIXED (long-horizon safety), {u, v, g} refitted;
CV train runs+W1 -> W2, runs+W2 -> W1, and full runs+W1+W2. Usage: r5_bridge2_tau.py <tau2> [form]."""
import sys
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r5_bridge2_fit as B2
import tiefit as T0
from tiefit import TH0

tau2 = float(sys.argv[1])
B2.FORM['f'] = sys.argv[2] if len(sys.argv) > 2 else 'wom'
base = T0.scores(TH0)
for keys in (['runs', 'w1'], ['runs', 'w2'], ['runs', 'w1', 'w2']):
    th, cost = T0.fit(['u', 'v', 'g'], keys, th_base=dict(TH0, tau2=tau2), x0=[0.005, 0.003, 4.0], lo=[1e-7, 1e-7, 1.0],
                      hi=[1.0, 1.0, 12.0])
    sc = T0.scores(th)
    print(f"{B2.FORM['f']} tau2={tau2} on {'+'.join(keys):12s}", {k: round(th[k], 5) for k in ('u', 'v', 'tau2', 'g')},
          {k: round(sc[k] - base[k], 4) for k in sc}, flush=True)
