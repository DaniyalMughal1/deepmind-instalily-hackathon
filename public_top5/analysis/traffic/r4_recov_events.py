"""Per-event (pulse / drain) loss of the R3 base vs traffic_recovery_cycle on every written local window."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4_recov_lab import recov, runs, preds, CTX, score_rows, OBS4  # noqa: E402


def segs(mask):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            out.append((i, j + 1))
            i = j + 1
        else:
            i += 1
    return out


def table(fn, label):
    print('==', label)
    tb, tn, nn = 0.0, 0.0, 0
    for r, p, c in zip(runs, preds, CTX):
        new = fn(r, p, c)
        w = np.zeros(r['T'], bool)
        for o in OBS4:
            w |= new[o] != p[o]
        for a, b in segs(w):
            ramp = c['ramp'][a]
            kind = 'pulse' if ramp > 0 else 'drain'
            row = []
            eb = en = 0.0
            for o in OBS4:
                sb = np.nanmean(1 - score_rows(p[o], r, o)[a:b]); sn = np.nanmean(1 - score_rows(new[o], r, o)[a:b])
                row.append(f"{o[0]}{o[-1]} {sb:.2f}->{sn:.2f}")
                eb += sb / 4; en += sn / 4
            tb += eb * (b - a); tn += en * (b - a); nn += b - a
            print(f"  {r['exp']:6s} t{a+1:4d}-{b:4d} {kind:5s} mean {eb:.3f}->{en:.3f} | " + ' '.join(row))
    print(f"  TOTAL rows {nn} mean loss {tb/nn:.3f} -> {tn/nn:.3f}")


if __name__ == '__main__':
    from r4_recov_build import CANDS
    table(recov(), 'clean pulses only (carry off)')
    table(recov(**CANDS['r4_recov']), 'r4_recov (candidate config)')
