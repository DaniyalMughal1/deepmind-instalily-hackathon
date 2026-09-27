"""Shrinkage path: log-params theta(lam) = base + lam * (full - base) for (ta, tb, tauT); ta base = 0 -> ta = lam * ta_full."""
import math
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/social_contagion')
import tiefit as T0
from tiefit import TH0

FULL = dict(ta=0.00328, tb=0.00813, tauT=71.8707)
base = T0.scores(TH0)
for lam in (0.25, 0.5, 0.6, 0.75, 1.0, 1.25):
    th = dict(TH0)
    th['ta'] = lam * FULL['ta']
    th['tb'] = math.exp(math.log(TH0['tb']) + lam * (math.log(FULL['tb']) - math.log(TH0['tb'])))
    th['tauT'] = math.exp(math.log(TH0['tauT']) + lam * (math.log(FULL['tauT']) - math.log(TH0['tauT'])))
    sc = T0.scores(th)
    pooled = (sc['runs'] - base['runs']) * 1800 / 2000 + (sc['w1'] - base['w1']) * 120 / 2000 + (sc['w2'] - base['w2']) * 80 / 2000
    print(f"lam {lam:4.2f} ta {th['ta']:.5f} tb {th['tb']:.5f} tauT {th['tauT']:6.1f}", {k: round(sc[k] - base[k], 4) for k in sc}, f"pooled {pooled:+.4f}")
