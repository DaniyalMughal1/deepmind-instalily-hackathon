"""L1 checks: exact adjoint gradient vs finite differences, contraction bound, runtime parity after JSON export."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import l1  # noqa: E402


def toy(seed=0, n=3, n_phi=4, n_obs=2, runs=2, T=60):
    rng = np.random.default_rng(seed)
    data = []
    for _ in range(runs):
        Phi = rng.uniform(-0.5, 1.5, (T, n_phi))
        Yt = rng.normal(size=(T, n_obs))
        w = np.ones(T)
        w[T // 2:] = rng.integers(0, 2, T - T // 2)
        data.append((Phi, Yt, rng.normal(size=n_obs), w))
    spec = l1.dims(n, n_phi, n_obs)
    size = sum(int(np.prod(s)) * (2 if c else 1) for _, s, c in spec)
    theta = rng.normal(0, 0.5, size)
    return data, spec, theta, sum(d[3].sum() for d in data)


def test_gradient_matches_finite_differences():
    data, spec, theta, n_tot = toy()
    r_max = 1.0 - 1.0 / 50.0
    f0, g = l1.loss_grad(theta, data, spec, r_max, n_tot)
    rng = np.random.default_rng(1)
    for i in rng.choice(len(theta), 40, replace=False):
        e = np.zeros_like(theta)
        e[i] = 1e-6
        num = (l1.loss_grad(theta + e, data, spec, r_max, n_tot)[0] - l1.loss_grad(theta - e, data, spec, r_max, n_tot)[0]) / 2e-6
        assert abs(num - g[i]) <= 1e-6 * max(1.0, abs(num)), (i, num, g[i])


def test_contraction_and_parity():
    data, spec, theta, n_tot = toy(seed=3)
    p = l1.unpack(theta, spec)
    lam = l1.lam_of(p, 1.0 - 1.0 / 300.0)
    assert np.all(np.abs(lam) < 1.0 - 1.0 / 300.0 + 1e-15)
    member = {"lam_re": lam.real.tolist(), "lam_im": lam.imag.tolist(), "D": p["D"].tolist(), "d": p["d"].tolist()}
    for k in ("B", "b", "xbar", "K", "C"):
        member[k + "_re"], member[k + "_im"] = p[k].real.tolist(), p[k].imag.tolist()
    m = l1.RT1.member(json.loads(json.dumps(member)))
    Phi, Yt, s0, w = data[0]
    _, Y = l1.RT1.rollout(m, Phi, s0)
    # the training loss is computed on exactly the runtime rollout
    r = Y - Yt
    expect = (w[:, None] * l1.DELTA ** 2 * (np.sqrt(1 + (r / l1.DELTA) ** 2) - 1)).sum() / w.sum()
    expect += l1.GAMMA * sum(float(np.sum(np.abs(p[k]) ** 2)) for k in ("B", "C", "D", "K"))
    got = l1.loss_grad(l1.pack({**p, "nu": p["nu"]}, spec), [data[0]], spec, 1.0 - 1.0 / 300.0, w.sum())[0]
    assert abs(got - expect) < 1e-10, (got, expect)
    # bounded for an adversarial long schedule
    big = np.full((20000, Phi.shape[1]), 1.5)
    _, Yb = l1.RT1.rollout(m, big, s0)
    assert np.all(np.isfinite(Yb))


if __name__ == "__main__":
    test_gradient_matches_finite_differences()
    test_contraction_and_parity()
    print("test_l1: ok")
