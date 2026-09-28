"""Round-6 traffic lab: base = top5/R5 (st7 V0 + TR-S1 ovg + route-starve); copy of r4lab with BASE switched. Regime tagging of every speed/flow step, loss tables,
and a variant evaluator (all rows, late t>1150, W2 fresh resets, per run). Variants: fn(run, base_pred, ctx) -> dict."""
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as LE  # noqa: E402

BASE = 'models/release/top5/R5/traffic'
C = ["signal_timing", "lane_closure", "toll", "ramp_metering", "freight_priority", "clearance_effort"]
OBS = ('flow_a', 'flow_b', 'speed_a', 'speed_b')
SP = ('speed_a', 'speed_b')
runs = LE.load_runs('traffic')
sig = LE.sigmas(runs)
preds = [LE.predict(BASE, r) for r in runs]
MOD = LE.load(BASE)
ST = {s['kind']: s for s in MOD._MODEL['structure']}
TDF, OVG, GATE = ST['traffic_demand_flow'], ST['traffic_speed_load_ovg'], ST['traffic_empty_gate']
D0, D5, KAP = TDF['D0'], TDF['D5'], TDF['kappa']


def since_true(mask):
    n = len(mask)
    out = np.empty(n)
    last = -10 ** 9
    for i in range(n):
        if mask[i]:
            last = i
        out[i] = i - last
    return out


def ctx(actions):
    A = np.array([[float(a[c]) for c in C] for a in actions])
    A[:, 0] = np.clip(A[:, 0], .1, .9)
    ramp, toll, sg = A[:, 3], A[:, 2], A[:, 0]
    q = ramp * D0 * (D5 / D0) ** (np.clip(toll, 0, 5) / 5)
    q2 = q / 2
    n = len(A)
    chg = np.ones(n, bool)
    if n > 1:
        chg[1:] = np.any(np.abs(np.diff(A, axis=0)) > 1e-9, axis=1)
    idx = np.where(chg, np.arange(n), 0)
    since = np.arange(n) - np.maximum.accumulate(idx)
    over = (ramp > 1e-9) & ((q2 > KAP * np.minimum(sg, 1 - sg)) | (q2 > 17.5))
    so = since_true(over)
    # gate masks
    closed = ramp <= 1e-9
    fresh = np.cumprod(closed).astype(bool)
    gm = {}
    for k, share in (('a', sg), ('b', 1 - sg)):
        credit = np.minimum(1.0, share / 0.5)
        dr = np.zeros(n, bool)
        clock = 0.0
        clk = np.zeros(n)
        for t in range(n):
            clock = clock + credit[t] if closed[t] else 0.0
            clk[t] = clock
            dr[t] = closed[t] and clock >= 50
        gm[k] = (fresh, dr & ~fresh, clk)
    # steps since last ramp>0 (for draining)
    s_open = since_true(~closed)
    return dict(A=A, ramp=ramp, toll=toll, sg=sg, q=q, q2=q2, since=since, over=over, so=so, gm=gm, closed=closed,
                s_open=s_open, lane=A[:, 1], clr=A[:, 5], frt=A[:, 4])


CTX = [ctx(r['actions']) for r in runs]


def regime(c, route):
    k = route
    fresh, dr, _ = c['gm'][k]
    ramp, q2, sg = c['ramp'], c['q2'], c['sg']
    share = sg if k == 'a' else 1 - sg
    over_r = q2 > KAP * share
    written = (ramp > 1e-9) & (c['since'] >= 25) & (q2 >= 3) & (q2 <= 17.5) & (q2 <= .9 * KAP * np.minimum(sg, 1 - sg)) & (c['so'] >= 60)
    reg = np.full(len(ramp), 'load_other', dtype=object)
    reg[written] = 'written'
    reg[(ramp > 1e-9) & ~written & (q2 < 3)] = 'light'
    reg[(ramp > 1e-9) & ~written & (q2 >= 3) & (c['so'] < 60) & (c['since'] >= 25) & ~c['over']] = 'ov_recent'
    reg[(ramp > 1e-9) & ~written & (c['since'] < 25) & ~c['over']] = 'trans'
    reg[(ramp > 1e-9) & c['over'] & ~over_r] = 'over_other'
    reg[(ramp > 1e-9) & over_r] = 'over_route'
    reg[(ramp <= 1e-9)] = 'draining'
    reg[dr] = 'drained'
    reg[fresh] = 'fresh'
    return reg


def score_rows(p, r, o):
    return 1.0 / (1.0 + np.abs(p - r['y'][o]) / sig[o])


def evaluate(fn, label, verbose=True, obs=SP):
    dsum = {'all': 0.0, 'late': 0.0, 'w2': 0.0, 'early': 0.0}
    dn = {'all': 0, 'late': 0, 'w2': 0, 'early': 0}
    per_run = {}
    written = 0
    for r, p, c in zip(runs, preds, CTX):
        new = fn(r, p, c)
        d = np.zeros(r['T'])
        for o in obs:
            if o in new:
                d += np.nan_to_num(score_rows(new[o], r, o) - score_rows(p[o], r, o))
                written += int(np.sum(new[o] != p[o]))
        d = d / 4.0
        per_run[r['exp']] = float(d.mean())
        dsum['all'] += d.sum(); dn['all'] += r['T']
        late = r['t'] > 1150
        dsum['late'] += d[late].sum(); dn['late'] += late.sum()
        dsum['early'] += d[~late].sum(); dn['early'] += (~late).sum()
        if r['exp'].startswith('W2'):
            dsum['w2'] += d.sum(); dn['w2'] += r['T']
    res = {k: dsum[k] / max(dn[k], 1) for k in dsum}
    res['per_run'] = per_run
    res['written'] = written
    if verbose:
        pr = ' '.join(f"{k.replace('W2-traffic-', 'W2')}:{v:+.4f}" for k, v in per_run.items())
        print(f"{label:36s} all {res['all']:+.5f} early {res['early']:+.5f} late {res['late']:+.5f} w2 {res['w2']:+.5f} wr {written:5d} | {pr}")
    return res


def loss_table():
    tab = {}
    tot = 0.0
    for r, p, c in zip(runs, preds, CTX):
        for o, k in (('speed_a', 'a'), ('speed_b', 'b')):
            reg = regime(c, k)
            s = score_rows(p[o], r, o)
            for g in np.unique(reg):
                sel = reg == g
                for tag, ss in (('all', sel), ('late', sel & (r['t'] > 1150)), ('W2', sel if r['exp'].startswith('W2') else sel & False)):
                    if ss.sum():
                        d = tab.setdefault((g, tag), [0, 0.0, 0.0, 0.0])
                        d[0] += int(ss.sum()); d[1] += float(np.nansum(1 - s[ss]))
                        d[2] += float(np.nansum(np.abs(p[o][ss] - r['y'][o][ss])))
                        d[3] += float(np.nansum(p[o][ss] - r['y'][o][ss]))
                        if tag == 'all':
                            tot += float(np.nansum(1 - s[ss]))
    print(f"{'regime':12s} {'tag':5s} {'n':>5s} {'meanloss':>8s} {'MAE':>6s} {'bias':>6s} {'share':>6s}")
    for (g, t), v in sorted(tab.items()):
        print(f"{g:12s} {t:5s} {v[0]:5d} {v[1]/v[0]:8.3f} {v[2]/v[0]:6.2f} {v[3]/v[0]:+6.2f} {v[1]/tot if t == 'all' else float('nan'):6.3f}")


def flow_loss():
    for o in ('flow_a', 'flow_b'):
        tot, late = [], []
        for r, p in zip(runs, preds):
            s = score_rows(p[o], r, o)
            tot.append(np.nanmean(1 - s))
        print(o, ' '.join(f"{r['exp']}:{v:.3f}" for r, v in zip(runs, tot)))


if __name__ == '__main__':
    print('sigma', {k: round(v, 3) for k, v in sig.items()})
    loss_table()
    flow_loss()
