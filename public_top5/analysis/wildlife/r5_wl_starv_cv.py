"""R5/R6 wildlife: starvation-coupling time constants (D = EMA_s2(EMA_s1(deficit))) and slow corridor tau, on the
symmetric R3/R4 law (tu=td=6, no cap) and on the r5 slew law (tu 8, td 6, cap 1/16). Same CV / late test."""
import sys, itertools
exec(open('public_top5/analysis/wildlife/r5_wl_slew_cv.py').read().rsplit("\nif __name__", 1)[0])
r0 = evaluate((6.0, 6.0, 1e9, 40.0, 10.0, 40.0))
for fast in ((6.0, 6.0, 1e9), (8.0, 6.0, 1 / 16)):
    for ts, s1, s2 in itertools.product((25.0, 40.0), (5.0, 10.0, 15.0), (20.0, 30.0, 40.0)):
        spec = fast + (ts, s1, s2); v = evaluate(spec)
        sys.stdout.write('fast %s ts %.0f s %.0f/%.0f cv1 %+.4f late1 %+.4f | cv.18 %+.4f late.18 %+.4f\n' % (fast[:2], ts, s1, s2, v[1.0][0] - r0[1.0][0], v[1.0][1] - r0[1.0][1], v[0.18][0] - r0[0.18][0], v[0.18][1] - r0[0.18][1]))
