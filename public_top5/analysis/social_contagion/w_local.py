"""W social_contagion local checks on the R9b base (k1c 0.30): deltas (x1e4) vs R9b by local subset
(train = E103L t<=1150, late = W1 continuation t>1150, e101, p1, noinc = E102A/B + W2, all) at 1.0x / 0.5x local sigma.
mode k1c: the k1c axis (+ k1w variants);  mode scan: one-parameter +-steps of every theta entry on A (k1c = A_K1C).
Usage: w_local.py k1c | scan [A_K1C]"""
import sys

import numpy as np

sys.path.insert(0, 'public_top5/analysis/social_contagion')
import r9_srcx_sim as S  # noqa: E402

T9 = dict(S.TH0, k1c=0.30)
KEYS = ('train', 'late', 'e101', 'p1', 'noinc', 'all')


def row(th, base, ks=(1.0, 0.5)):
    out = []
    for k in ks:
        sp = S.scores(th, k)
        out.append(' '.join(f'{key}:{1e4 * (sp[key] - base[k][key]):+6.0f}' for key in KEYS))
    return ' | '.join(out)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'k1c'
    base = {k: S.scores(T9, k) for k in (1.0, 0.5)}
    print('R9b abs', {k: {kk: round(v, 4) for kk, v in base[k].items()} for k in base}, flush=True)
    if mode == 'k1c':
        for v in (0.28, 0.26, 0.25, 0.24, 0.23, 0.22, 0.20, 0.18):
            print(f'k1c={v:.2f}          ', row(dict(T9, k1c=v), base), flush=True)
        for v, w in ((0.24, 0.41), (0.24, 0.42), (0.24, 0.43), (0.22, 0.42), (0.25, 0.42), (0.30, 0.42)):
            print(f'k1c={v:.2f} k1w={w:.2f}', row(dict(T9, k1c=v, k1=w), base), flush=True)
    else:
        a = float(sys.argv[2]) if len(sys.argv) > 2 else 0.24
        A = dict(T9, k1c=a)
        baseA = {k: S.scores(A, k) for k in (1.0, 0.5)}
        print(f'A (k1c={a}) vs R9b', row(A, base), flush=True)
        extra = {'kEc': A['kE'], 'k0c': A['k0'], 'phi': 0.0}
        for name in list(S.TH0) + list(extra):
            if name in ('k1c',):
                continue
            v0 = A.get(name, extra.get(name))
            for f in (0.9, 1.1) if name != 'phi' else (None,):
                th = dict(A)
                th[name] = v0 * f if f is not None else 0.05
                if name in ('T2max',):
                    continue
                print(f'{name:6s} {v0:9.4f} x{f}', row(th, baseA), flush=True)


if __name__ == '__main__':
    main()
