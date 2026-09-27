"""Fine g grid for the pacing throttle, per run and per regime; plus exposure on test-like 4,000-step schedules."""
import json
import sys
from pathlib import Path
import numpy as np
exec(open('public_top5/analysis/ad_auction/pacing.py').read().split("print('spend replica ok')")[0])

G = [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
print('per-run win_rate score gain (all rows of run) and system-equivalent (/3)')
for R in rows:
    r = R['run']
    w, f, y = R['p']['win_rate'], R['f'], r['y']['win_rate']
    sc = lambda z, m: np.nanmean((1 / (1 + np.abs(z - y) / sig['win_rate']))[m])
    m_all = np.ones(r['T'], bool)
    print(f"{r['exp']:6s}", ' '.join(f"g{g}:{sc(w*f**g,m_all)-sc(w,m_all):+.4f}" for g in G))
    if r['exp'] == 'E103L':
        m = r['t'] > 1150
        print(f"{'late':6s}", ' '.join(f"g{g}:{sc(w*f**g,m)-sc(w,m):+.4f}" for g in G))
        m = r['t'] <= 1150
        print(f"{'early':6s}", ' '.join(f"g{g}:{sc(w*f**g,m)-sc(w,m):+.4f}" for g in G))
tot = {g: [] for g in G + [0]}
for R in rows:
    r = R['run']
    w, f, y = R['p']['win_rate'], R['f'], r['y']['win_rate']
    for g in G + [0]:
        tot[g].append(1 / (1 + np.abs(w * f ** g - y) / sig['win_rate']))
b = np.mean(np.concatenate(tot[0]))
print('pooled all rows', ' '.join(f"g{g}:{np.mean(np.concatenate(tot[g]))-b:+.4f}" for g in G))

# exposure on test-like schedules
sys.path.insert(0, 'build')
from _runner import schedule
meta = json.loads(Path('static/kit_meta.json').read_text())['ad_auction']
census = json.loads(Path('static/census_summary.json').read_text())['ad_auction']['stats']
rng = np.random.default_rng(20260927)
fr, dlt, lvl = [], [], []
for ep in range(24):
    init = {k: float(rng.uniform(census[k]['quantiles']['min'], census[k]['quantiles']['max'])) for k in meta['observables']}
    sched = schedule(meta, 4000, rng)
    rr = {'initial': init, 'actions': sched, 'y': {o: None for o in meta['observables']}}
    p = le.predict(F, rr)
    bid = ctrl(sched, 'bid', 1.5, 0, 5); cap = ctrl(sched, 'budget_cap', 20, 0, 100); br = ctrl(sched, 'targeting_breadth', .55, .1, 1)
    S, PO = reach_po(PAR, p['win_rate'], bid, cap, br, RS['edges'])
    w = p['win_rate']
    f = np.where((w > 0) & (PO > 1e-12), np.minimum(1.0, cap / np.maximum(w * PO, 1e-12)), 1.0)
    fr.append((f < 0.999).mean())
    dlt.append(np.abs(w - w * f ** 0.75).mean() / sig['win_rate'])
    lvl.append(((f < 0.999) & (np.arange(4000) >= 1150)).sum() / 2850)
print('test-like exposure (f<.999): mean %.3f  per-ep %s' % (np.mean(fr), np.round(fr, 2)))
print('late (t>=1150) exposure %.3f; mean |dwin|/sig at g=.75 %.4f' % (np.mean(lvl), np.mean(dlt)))
