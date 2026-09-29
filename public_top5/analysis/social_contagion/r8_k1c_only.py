"""R8: campaign-only incentive sensitivity (k1c; relationship recruits keep k1) — CV companion of r8_srcconv_fit.py.
Fit on E103L t<=1150 -> score W1 (t>1150), other runs (E101/E102/P1/W2 out-of-run); and fit on all rows."""
import sys
sys.argv = ['x']
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r8_srcconv_fit as S
b1, bp = S.scores(S.TH0), S.scores(S.TH0, S.KPUB)
for keys in (['train'], ['all']):
    th, cost = S.fit(['k1c'], keys, [S.TH0['k1'] * 0.7], [1e-5], [2.0])
    s1, sp = S.scores(th), S.scores(th, S.KPUB)
    print('k1c on', '+'.join(keys), round(th['k1c'], 5), 'loc', {k: round(s1[k] - b1[k], 4) for k in s1},
          'pub', {k: round(sp[k] - bp[k], 4) for k in sp}, flush=True)
for k1c in (0.25, 0.3, 0.35):
    th = dict(S.TH0, k1c=k1c)
    s1, sp = S.scores(th), S.scores(th, S.KPUB)
    print('grid k1c', k1c, 'loc', {k: round(s1[k] - b1[k], 4) for k in s1}, 'pub', {k: round(sp[k] - bp[k], 4) for k in sp}, flush=True)
