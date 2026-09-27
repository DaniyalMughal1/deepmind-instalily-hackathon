"""Local deltas vs R2 for the order0 drain rule: MULT (load-length scaling) and N0 (fixed clearing time)."""
import sys
sys.path.insert(0, 'public_top5/analysis/supply_chain')
from common import MODEL, variant, summary

late = lambda r: r['t'] > 1150
for mult in (1.0, 0.5, 0.0):
    for n0 in (60, 70, 80, 90, 100):
        def ed(m, mult=mult, n0=n0):
            m['structure'][0]['MULT'] = mult
            m['structure'][0]['N0'] = n0
        v = variant(ed)
        summary(v, MODEL, 'MULT %.1f N0 %d all' % (mult, n0))
        summary(v, MODEL, 'MULT %.1f N0 %d late' % (mult, n0), late)
