"""Offline tests for src/gw.py against a fake gateway with real idempotency semantics.

  .venv/bin/python tests/test_gw.py
"""
import hashlib
import json
import os
import random
import sys
import tempfile
from pathlib import Path

os.environ["GT_DATA_DIR"] = tempfile.mkdtemp(prefix="gt_gw_test_")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import httpx  # noqa: E402
import gw  # noqa: E402

gw.RETRY_BACKOFF = [0, 0, 0]
META = json.loads((ROOT / "static" / "kit_meta.json").read_text())


class FakeGateway:
    """Mimics the documented behaviour: reset replaces the system's live run, steps cost 1,
    out-of-bounds steps are refused for free, a repeated Idempotency-Key replays the response."""

    def __init__(self):
        self.remaining = {s: 2000 for s in META}
        self.live = {}                 # system -> run_id
        self.run_system = {}           # run_id -> system
        self.cache = {}                # key -> (payload hash, response)
        self.drop_responses = 0        # lose this many responses AFTER charging (simulated network failure)
        self.fail_steps_after = None   # once this many new steps were charged, every /step response is lost
        self.steps_charged = 0
        self.rng = random.Random(0)

    def handler(self, request):
        path = request.url.path
        if request.method == "GET" and path.startswith("/budget/"):
            s = path.split("/")[-1]
            return httpx.Response(200, json={"simulator_steps_remaining": self.remaining[s], "remaining": self.remaining[s]})
        body = json.loads(request.content or b"{}")
        key = request.headers.get("Idempotency-Key")
        digest = hashlib.sha1(request.content).hexdigest()
        if path == "/step" and self.fail_steps_after is not None and self.steps_charged >= self.fail_steps_after:
            if key not in self.cache:          # the server still processes (and charges) the step
                self._charge_step(body, key, digest)
            raise httpx.ConnectError("simulated outage mid-run")
        if key in self.cache:
            cached_digest, cached = self.cache[key]
            if cached_digest != digest:
                return httpx.Response(422, json={"detail": "idempotency key reused with different payload"})
            return self._maybe_drop(httpx.Response(200, json=cached))
        if path == "/reset":
            s = body["system_id"]
            run_id = f"run-{self.rng.getrandbits(48):012x}"
            self.live[s], self.run_system[run_id] = run_id, s
            resp = {"run_id": run_id, "observation": {o: self.rng.uniform(0, 10) for o in META[s]["observables"]}}
        elif path == "/step":
            status, resp = self._charge_step(body, key, digest)
            if status != 200:
                return httpx.Response(status, json=resp)
            return self._maybe_drop(httpx.Response(200, json=resp))
        else:
            return httpx.Response(404)
        self.cache[key] = (digest, resp)
        return self._maybe_drop(httpx.Response(200, json=resp))

    def _charge_step(self, body, key, digest):
        run_id = body["run_id"]
        s = self.run_system.get(run_id)
        if s is None or self.live.get(s) != run_id:
            return 409, {"detail": "run replaced or unknown"}
        for c, v in body["intervention"].items():
            lo, hi = META[s]["bounds"][c]
            if not lo <= v <= hi:
                return 422, {"detail": "out of bounds"}
        self.remaining[s] -= 1
        self.steps_charged += 1
        resp = {"observation": {o: self.rng.uniform(0, 10) for o in META[s]["observables"]}}
        self.cache[key] = (digest, resp)
        return 200, resp

    def _maybe_drop(self, response):
        if self.drop_responses > 0:
            self.drop_responses -= 1
            raise httpx.ConnectError("simulated lost response")
        return response


def gateway(fake):
    return gw.Gateway(url="http://fake", key="test", transport=httpx.MockTransport(fake.handler))


def main():
    fake = FakeGateway()
    g = gateway(fake)
    s = "market"
    r = META[s]["r"]
    actions = [dict(r) for _ in range(30)]

    # 1. a normal run is logged and reconciles
    run_id, initial, obs = g.run(s, actions, "E001", "unit")
    assert len(obs) == 30 and fake.remaining[s] == 1970 and g.logged_charged_steps(s) == 30
    print("ok  normal run: 30 charged, 30 logged")

    # 2. lost responses are retried with the SAME key -> no double charge
    fake.drop_responses = 2
    g.run(s, actions[:10], "E002", "lost-responses")
    assert fake.remaining[s] == 1960, fake.remaining[s]
    g.reconcile(s)
    print("ok  lost responses retried with same key, no double charge")

    # 3. hard failure mid-run (retries exhausted) -> resume finishes without double charge
    fake.fail_steps_after = fake.steps_charged + 12
    try:
        g.run(s, actions, "E003", "crash", long=True)
        raise AssertionError("expected failure")
    except RuntimeError:
        pass
    fake.fail_steps_after = None
    crashed = max((gw.DATA / "runs" / s).glob("*.jsonl"), key=lambda p: p.stat().st_mtime).stem
    (gw.DATA / "locks" / f"{s}.lock").unlink(missing_ok=True)   # the crashed process's lock
    assert g.open_long_run(s) is not None, "long-run marker must survive a crash"
    g.resume(s, crashed)
    assert fake.remaining[s] == 1930 and g.open_long_run(s) is None
    g.reconcile(s)
    print("ok  crash + resume: exactly 30 charged, long-run marker cleared")

    # 4. long-run guard refuses resets while a long run is open
    (gw.DATA / "locks" / f"{s}.longrun").write_text(json.dumps({"run_id": "x", "exp_id": "E9", "since": "now"}))
    try:
        g.reset(s, "should-refuse")
        raise AssertionError("reset should have been refused")
    except SystemExit as exc:
        assert "REFUSED" in str(exc)
    (gw.DATA / "locks" / f"{s}.longrun").unlink()
    print("ok  long-run guard refuses resets")

    # 5. out-of-bounds actions are rejected client-side before any reset or charge
    bad = dict(r, interest_rate=0.5)
    try:
        g.run(s, [bad], "E004", "oob")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    assert fake.remaining[s] == 1930
    print("ok  out-of-bounds rejected before spending")

    # 6. reconciliation catches spending that bypassed the WAL
    fake.remaining[s] -= 1
    try:
        g.reconcile(s)
        raise AssertionError("expected reconcile failure")
    except SystemExit as exc:
        assert "RECONCILE FAIL" in str(exc)
    fake.remaining[s] += 1
    print("ok  reconciliation detects unlogged spend")

    # 7. every reset is a census sample with a unique run_id
    census = [json.loads(l) for l in (gw.DATA / "census" / f"{s}.jsonl").read_text().splitlines()]
    assert len({c["run_id"] for c in census}) == len(census)
    print(f"ok  census logged {len(census)} resets, run_ids unique")

    # 8. reroll accepts a draw near the target (threshold loosens with tries)
    res = g.reroll(s, "reroll-test", target={"price": (5.0, 1.0)}, tol=0.5)
    assert res["reroll"]["tries"] >= 1
    print(f"ok  reroll accepted after {res['reroll']['tries']} tries (distance {res['reroll']['distance']})")
    print("ALL GW TESTS PASSED")


if __name__ == "__main__":
    main()
