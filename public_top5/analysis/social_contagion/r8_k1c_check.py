"""R8/R9 checks for cand8 social folders: parity (k1c=k1, kc=0 -> R5; breach params -> cand6 r7_breach_alone),
local scores (local sigma and 0.22 x local) on train (E103L t<=1150), late (W1 t>1150), other runs (out-of-run incl. W2),
and a kc/tauC grid on top of A for r9_breach_onA."""
import copy
import json
import sys
import numpy as np
sys.path.insert(0, 'public_top5/tools')
import localeval as le

runs = le.load_runs('social_contagion')
sig = le.sigmas(runs)
C = 'models/release/top5/cand8/social_contagion/'
R5 = 'models/release/top5/R5/social_contagion'


def masks(r):
    t, L = r['t'], r['exp'] == 'E103L'
    return {'train': np.full(r['T'], L) & (t <= 1150), 'late': np.full(r['T'], L) & (t > 1150),
            'other': np.full(r['T'], not L), 'w2': np.full(r['T'], r['exp'].startswith('W2')), 'all': np.ones(r['T'], bool)}


def score_preds(preds, k=1.0):
    acc = {}
    for r, p in zip(runs, preds):
        S = np.column_stack([1 / (1 + np.abs(p[o] - r['y'][o]) / (k * sig[o])) for o in sig])
        for key, m in masks(r).items():
            ok = m & ~np.isnan(S[:, 0])
            acc.setdefault(key, []).append(S[ok])
    return {key: float(np.mean(np.vstack(v))) for key, v in acc.items()}


def preds_of(mod):
    return [{o: np.array([row[o] for row in mod.predict(dict(r['initial']), list(r['actions']), {})]) for o in sig} for r in runs]


def with_theta(folder, upd):
    mod = le.load(folder)
    m = json.loads(open(folder + '/model.json').read())
    m['structure'][-1]['theta'].update(upd)
    mod._MODEL = m
    return mod


if __name__ == '__main__':
    base = preds_of(le.load(R5))
    k1 = json.loads(open(R5 + '/model.json').read())['structure'][-1]['theta']['k1']
    par = preds_of(with_theta(C + 'r8_k1c', {'k1c': k1}))
    print('parity A(k1c=k1) vs R5 max|d|', max(float(np.max(np.abs(a[o] - b[o]))) for a, b in zip(par, base) for o in sig))
    bal = preds_of(le.load(C + 'r9_breach_alone'))
    r7 = preds_of(le.load('models/release/top5/cand6/social_contagion/r7_breach_alone'))
    print('parity B_alone vs cand6 r7_breach_alone max|d|', max(float(np.max(np.abs(a[o] - b[o]))) for a, b in zip(bal, r7) for o in sig))
    b1, bp = score_preds(base), score_preds(base, 0.22)
    print('R5 loc', {k: round(v, 4) for k, v in b1.items()}, 'pub', {k: round(v, 4) for k, v in bp.items()})

    def rep(tag, P):
        s1, sp = score_preds(P), score_preds(P, 0.22)
        print(f'{tag:28s} loc', {k: round(s1[k] - b1[k], 4) for k in s1}, 'pub', {k: round(sp[k] - bp[k], 4) for k in sp}, flush=True)
        return s1, sp
    A = preds_of(le.load(C + 'r8_k1c'))
    rep('A r8_k1c', A)
    rep('B_alone r9_breach_alone', bal)
    best = None
    for kc in (0.005, 0.0097, 0.015):
        for tauC in (8.92, 12.25):
            P = preds_of(with_theta(C + 'r8_k1c', {'kc': kc, 'tauC': tauC}))
            s1, sp = rep(f'onA kc={kc} tauC={tauC}', P)
            key = s1['train']
            if best is None or key > best[0]:
                best = (key, kc, tauC)
    print('best on train (onA)', best)
    json.dump({'kc': best[1], 'tauC': best[2]}, open('public_top5/analysis/social_contagion/r9_breach_onA_params.json', 'w'))
