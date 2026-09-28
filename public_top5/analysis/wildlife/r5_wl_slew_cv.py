"""R5 wildlife: slew-limited corridor recovery for the predator law. Fast corridor state z (0..1):
  c > z: z += (c - z) / tau_up          (open: emigration, first-order)
  c < z: z -= min((z - c) / tau_dn, cap) (close: re-settlement rate-limited -> near-linear recovery, no long tail)
law = a + b_f z + b_s EMA40(c) + g EMA40(EMA10(deficit)). Same fit rows / block-CV / late test as r5_wl_asym_cv.py."""
import sys, itertools
sys.path.insert(0, 'public_top5/analysis/wildlife')
exec(open('public_top5/analysis/wildlife/r5_wl_asym_cv.py').read().split("if __name__")[0])
def slew(c, tu, td, cap):
    z = np.empty(len(c)); p = 0.0
    for i, v in enumerate(c):
        if v > p: p = p + (v - p) / tu
        else: p = p - min((p - v) / td, cap)
        z[i] = p
    return z
def F(r, prey, spec):
    tu, td, cap, ts, s1, s2 = spec
    c = ctrl(r, 'corridor_access')
    s = np.clip((100.0 - np.maximum(prey, 0)) / 100.0, 0, None)
    return np.column_stack([slew(c, tu, td, cap), ema(c, ts), ema(ema(s, s1), s2), np.ones(len(c))])
if __name__ == '__main__':
    r0 = evaluate((6.0, 6.0, 1e9, 40.0, 10.0, 40.0))
    sys.stdout.write('ref cv1 %.4f late1 %.4f | cv.18 %.4f late.18 %.4f\n' % (r0[1.0][0], r0[1.0][1], r0[0.18][0], r0[0.18][1]))
    TU = [float(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else [3.0, 4.0, 5.0, 6.0]
    for spec in itertools.product(TU, (2.0, 4.0, 6.0), (1/8, 1/12, 1/16, 1/20, 1/25), (40.0,), (10.0,), (40.0,)):
        v = evaluate(spec)
        sys.stdout.write('tu %.0f td %.0f cap 1/%.0f cv1 %+.4f late1 %+.4f | cv.18 %+.4f late.18 %+.4f\n' % (spec[0], spec[1], 1/spec[2], v[1.0][0] - r0[1.0][0], v[1.0][1] - r0[1.0][1], v[0.18][0] - r0[0.18][0], v[0.18][1] - r0[0.18][1]))
