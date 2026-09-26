"""Offline tests for Gateway.extend (continuing a guarded long run with a sealed design) against the fake gateway.

  .venv/bin/python tests/test_gw_extend.py
"""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["GT_DATA_DIR"] = tempfile.mkdtemp(prefix="gt_ext_test_")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import httpx  # noqa: E402
import gw  # noqa: E402
from test_gw import META, FakeGateway, gateway  # noqa: E402

gw.RETRY_BACKOFF = [0, 0, 0]


class Fake404(FakeGateway):
    """Same fake, but a superseded run answers 404 like the real gateway ("Unknown or superseded run")."""

    def _charge_step(self, body, key, digest):
        status, resp = super()._charge_step(body, key, digest)
        return (404, {"detail": "Unknown or superseded run"}) if status == 409 else (status, resp)


def design(system, run_id, start_t, actions, design_id):
    return {"design_id": design_id, "system": system, "parent_run_id": run_id, "start_t": start_t,
            "actions": actions, "actions_sha256": gw.actions_sha256(actions)}


def guard(system, run_id):
    (gw.DATA / "locks").mkdir(parents=True, exist_ok=True)
    (gw.DATA / "locks" / f"{system}.longrun").write_text(json.dumps({"run_id": run_id, "exp_id": "E103L", "since": "t"}))


def refused(fn, needle):
    try:
        fn()
    except SystemExit as exc:
        assert needle in str(exc), exc
        return
    raise AssertionError(f"expected refusal containing {needle!r}")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    fake = FakeGateway()
    g = gateway(fake)
    s = "market"
    r, p = META[s]["r"], META[s]["p"]
    long_actions = [dict(r) for _ in range(20)]

    # a finished long run whose guard is reinstated (tonight's situation)
    run_id, _, _ = g.run(s, long_actions, "E103L", "long", long=True)
    assert g.open_long_run(s) is None and fake.remaining[s] == 1980
    guard(s, run_id)
    parent = gw.DATA / "runs" / s / f"{run_id}.jsonl"
    parent_sha = sha(parent)

    # 1. probe: exactly one step, logged in its own reserve segment; the original run log is untouched
    ext = [dict(p) for _ in range(5)] + [dict(r) for _ in range(3)]
    d1 = design(s, run_id, 21, ext, "W1-market")
    obs = g.extend(d1, max_steps=1)
    seg = gw.DATA / "reserve" / s / f"{run_id}.W1-market.jsonl"
    log = gw.read_jsonl(seg)
    assert len(obs) == 1 and fake.remaining[s] == 1979 and sha(parent) == parent_sha
    assert [x["t"] for x in log if x["kind"] == "ok"] == [21]
    g.reconcile(s)
    print("ok  probe: 1 step charged, logged in data/reserve, parent log byte-identical")

    # 2. continue: the rest of the design, contiguous t, keys never collide with the parent run
    obs = g.extend(d1)
    log = gw.read_jsonl(seg)
    assert len(obs) == 7 and fake.remaining[s] == 1972
    assert [x["t"] for x in log if x["kind"] == "ok"] == list(range(21, 29))
    keys = [x["key"] for x in gw.read_jsonl(parent) + log if x["kind"] == "ok"]
    assert len(keys) == len(set(keys)) == 28 and g.logged_charged_steps(s) == 28
    assert g.extend(d1) == [] and fake.remaining[s] == 1972
    assert g.open_long_run(s)["run_id"] == run_id
    g.reconcile(s)
    print("ok  continue: t 21-28 contiguous, 28 unique keys, repeat call sends nothing, guard stays")

    # 3. refusals before any spend: tampered schedule, wrong start, unguarded run, other run, bad id, out of bounds
    bad = dict(d1, actions=[dict(r) for _ in range(8)], design_id="W1b")
    refused(lambda: g.extend(bad), "sealed actions_sha256")
    refused(lambda: g.extend(design(s, run_id, 30, ext, "W1c")), "run " + run_id + " is at t=28")
    refused(lambda: g.extend(design(s, "other-run", 29, ext, "W1d")), "not the guarded long run")
    refused(lambda: g.extend(design(s, run_id, 29, ext, "../x")), "bad design_id")
    oob = [dict(r, interest_rate=0.5)]
    try:
        g.extend(design(s, run_id, 29, oob, "W1e"))
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    (gw.DATA / "locks" / f"{s}.longrun").unlink()
    refused(lambda: g.extend(design(s, run_id, 29, ext, "W1f")), "not the guarded long run")
    guard(s, run_id)
    assert fake.remaining[s] == 1972
    print("ok  tampered / misaligned / unguarded / foreign / bad-id / out-of-bounds designs refused, nothing spent")

    # 4. lost responses and a mid-extension outage: resent with the same key, never double-charged
    d2 = design(s, run_id, 29, [dict(r) for _ in range(6)], "W2-market")
    fake.drop_responses = 2
    g.extend(d2, max_steps=2)
    assert fake.remaining[s] == 1970
    fake.fail_steps_after = fake.steps_charged + 2
    try:
        g.extend(d2)
        raise AssertionError("expected an outage")
    except RuntimeError:
        pass
    fake.fail_steps_after = None
    (gw.DATA / "locks" / f"{s}.lock").unlink(missing_ok=True)   # the crashed process's lock
    g.extend(d2)
    assert fake.remaining[s] == 1966 and g.logged_charged_steps(s) == 34
    g.reconcile(s)
    print("ok  lost responses + outage mid-extension: resumed, exactly 6 charged")

    # 5. a superseded run: the refusal is logged, nothing is charged, later attempts are refused client-side
    for s2, Fake in (("traffic", FakeGateway), ("wildlife", Fake404)):    # own system: own logs and budget
        f2 = Fake()
        g2 = gateway(f2)
        r2 = META[s2]["r"]
        rid, _, _ = g2.run(s2, [dict(r2) for _ in range(20)], "E103L", "long", long=True)
        guard(s2, rid)
        g2.reset(s2, "someone reset it", allow_long_reset=True)
        d3 = design(s2, rid, 21, [dict(r2) for _ in range(5)], f"W1-{s2}")
        before = f2.remaining[s2]
        refused(lambda: g2.extend(d3, max_steps=1), "EXTENSION REFUSED")
        assert f2.remaining[s2] == before
        refused(lambda: g2.extend(d3, max_steps=1), "already refused")
        g2.reconcile(s2)
        print(f"ok  superseded run ({'404' if Fake is Fake404 else '409'}): refusal logged, 0 charged")

    # 6. data versioning: the v1 loaders never see reserve data
    import l2v1
    tags = sorted(x["tag"] for x in l2v1.load_runs(s))
    assert "E103L" in tags and all(not t.startswith("W") for t in tags)
    n_before = len(l2v1.load_runs(s))
    refused(lambda: g.release_long_run(s, "other-run"), "not the guarded long run")
    g.release_long_run(s, run_id)
    assert g.open_long_run(s) is None
    rid2, _, _ = g.run(s, [dict(r) for _ in range(4)], "W2R-market", "reserve fresh reset", store="reserve")
    assert (gw.DATA / "reserve" / s / f"{rid2}.jsonl").exists() and len(l2v1.load_runs(s)) == n_before
    g.reconcile(s)
    print("ok  reserve data (extension segments, fresh reserve runs) invisible to the v1 loaders; reconcile counts it")

    # 7. fallback fresh-reset designs (run-design): refused under the guard, strict box reroll, each runs at most once
    f3 = FakeGateway()
    g3 = gateway(f3)
    s3 = "reservoir"
    r3 = META[s3]["r"]
    rid, _, _ = g3.run(s3, [dict(r3) for _ in range(20)], "E103L", "long", long=True)
    guard(s3, rid)
    n_v1 = len(l2v1.load_runs(s3))
    o0 = META[s3]["observables"][0]
    fb = {"design_id": "W1-reservoir-FB", "system": s3, "actions": [dict(r3) for _ in range(6)],
          "reroll": {"accept": {o0: [2.0, 8.0]}, "max_tries": 50}}
    fb["actions_sha256"] = gw.actions_sha256(fb["actions"])
    before = f3.remaining[s3]
    refused(lambda: g3.run_design(fb), "long run")                       # the guard blocks the reset
    g3.release_long_run(s3, rid)
    refused(lambda: g3.run_design(dict(fb, actions=[dict(r3) for _ in range(7)])), "sealed actions_sha256")
    refused(lambda: g3.run_design(dict(fb, design_id="W1-x", reroll={"accept": {o0: [20.0, 30.0]}, "max_tries": 5})),
            "REROLL FAILED")                                              # resets only, no step sent
    assert f3.remaining[s3] == before
    rid2, init, obs = g3.run_design(fb)
    head = gw.read_jsonl(gw.DATA / "reserve" / s3 / f"{rid2}.jsonl")[0]
    assert 2.0 <= init[o0] <= 8.0 and len(obs) == 6 and f3.remaining[s3] == before - 6
    assert head["exp_id"] == "W1-reservoir-FB" and head["reroll"]["tries"] >= 1
    refused(lambda: g3.run_design(fb), "never rerun")
    fbt = dict(fb, design_id="W1-reservoir-FB2", reroll={"target": {o0: [5.0, 1.0]}, "tol": 1.0, "max_tries": 30})
    g3.run_design(fbt)
    assert f3.remaining[s3] == before - 12 and len(l2v1.load_runs(s3)) == n_v1
    g3.reconcile(s3)
    print("ok  run-design: refused under the guard / tampered / impossible box (0 charged); box + target rerolls; once only")
    print("ALL EXTEND TESTS PASSED")


if __name__ == "__main__":
    main()
