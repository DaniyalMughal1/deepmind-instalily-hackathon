"""Day-1 API semantics test (spends 1-2 credits, 3 only if the server double-charges).

Answers, before any other paid work:
  1. Does resending a reset with the same key return the same run?
  2. Is an out-of-bounds step refused for free?
  3. Does resending a step with the same key replay the observation without charging?
  4. What happens when a step key is reused with a DIFFERENT payload?
  5. Is run replacement per system or global? (reset B, then step A's run)
  6. Is the old run refused after a reset on the same system?
  7. Latency of reset and step.
Results -> data/api_semantics.json (run_pilots.py refuses to parallelize unless 5 == per system).

  .venv/bin/python src/api_test.py [system_a] [system_b]
"""
import json
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gw import DATA, Gateway, GatewayError, append_jsonl, now, step_key  # noqa: E402


def timed(fn, *a, **k):
    t0 = time.monotonic()
    try:
        return fn(*a, **k), None, round(time.monotonic() - t0, 3)
    except (GatewayError, Exception) as exc:  # record every outcome, never abort mid-test
        return None, f"{type(exc).__name__}: {exc}", round(time.monotonic() - t0, 3)


def log_charge(system, run_id, t, key, action, observation, note):
    """Keep the WAL complete so reconciliation stays exact."""
    wal = DATA / "runs" / system / f"{run_id}.jsonl"
    append_jsonl(wal, {"kind": "sent", "t": t, "key": key, "action": action, "ts": now(), "note": note})
    append_jsonl(wal, {"kind": "ok", "t": t, "key": key, "observation": observation, "ts": now(), "note": note})


def main():
    a = sys.argv[1] if len(sys.argv) > 1 else "market"
    b = sys.argv[2] if len(sys.argv) > 2 else "ad_auction"
    out = {"ts": now(), "system_a": a, "system_b": b}
    with Gateway() as g, g.lock(a), g.lock(b):
        g.reconcile(a)
        g.reconcile(b)
        r_action = {c: float(v) for c, v in g.meta[a]["r"].items()}
        p_action = {c: float(v) for c, v in g.meta[a]["p"].items()}
        budget0 = g.budget(a)

        # 1. reset replay
        key_r = str(uuid.uuid4())
        r1, e1, lat_reset = timed(g._request, "POST", "/reset", {"system_id": a}, idem_key=key_r, retry=False)
        r2, e2, _ = timed(g._request, "POST", "/reset", {"system_id": a}, idem_key=key_r, retry=False)
        out["reset_latency_s"] = lat_reset
        out["reset_same_key_same_run"] = bool(r1 and r2 and r1["run_id"] == r2["run_id"])
        out["reset_errors"] = [e for e in (e1, e2) if e]
        for res in (r1, r2):
            if res:
                append_jsonl(DATA / "census" / f"{a}.jsonl", {"ts": now(), "system": a, "run_id": res["run_id"],
                                                              "observation": res["observation"], "purpose": "api_test"})
        run = (r2 or r1)["run_id"]
        append_jsonl(DATA / "runs" / a / f"{run}.jsonl", {"kind": "header", "system": a, "run_id": run,
                                                          "exp_id": "API", "purpose": "api_test", "long": False,
                                                          "initial": (r2 or r1)["observation"], "ts": now()})

        # 2. out-of-bounds step
        c0 = next(iter(g.meta[a]["bounds"]))
        oob = dict(r_action, **{c0: g.meta[a]["bounds"][c0][1] + 1.0})
        _, err, _ = timed(g._request, "POST", "/step", {"run_id": run, "intervention": oob},
                          idem_key=str(uuid.uuid4()), retry=False)
        out["oob_refused"] = err is not None
        out["oob_error"] = err
        out["oob_charged"] = g.budget(a) != budget0

        # 3. valid step, then replay the same key
        k1 = step_key(run, 1, r_action)
        s1, err, lat_step = timed(g._request, "POST", "/step", {"run_id": run, "intervention": r_action},
                                  idem_key=k1, retry=False)
        out["step_latency_s"], out["step_error"] = lat_step, err
        if s1:
            log_charge(a, run, 1, k1, r_action, s1["observation"], "api_test step 1")
        budget1 = g.budget(a)
        s1b, err, _ = timed(g._request, "POST", "/step", {"run_id": run, "intervention": r_action},
                            idem_key=k1, retry=False)
        out["replay_same_observation"] = bool(s1 and s1b and s1b["observation"] == s1["observation"])
        out["replay_charged"] = g.budget(a) != budget1
        out["replay_error"] = err

        # 4. same key, different payload
        budget2 = g.budget(a)
        s1c, err, _ = timed(g._request, "POST", "/step", {"run_id": run, "intervention": p_action},
                            idem_key=k1, retry=False)
        out["key_reuse_other_payload"] = "refused" if err else ("accepted_and_charged" if g.budget(a) != budget2
                                                                 else "accepted_replayed")
        out["key_reuse_error"] = err
        if s1c and g.budget(a) != budget2:
            log_charge(a, run, 2, k1 + "#otherpayload", p_action, s1c["observation"], "api_test key reuse (charged!)")

        # 5. cross-system replacement: reset B, then step A's live run
        rb = g.reset(b, "api_test")
        tnext = 3 if out["key_reuse_other_payload"] == "accepted_and_charged" else 2
        k2 = step_key(run, tnext, r_action)
        s2, err, _ = timed(g._request, "POST", "/step", {"run_id": run, "intervention": r_action},
                           idem_key=k2, retry=False)
        out["replacement_scope"] = "per_system" if s2 else "global"
        out["cross_system_error"] = err
        if s2:
            log_charge(a, run, tnext, k2, r_action, s2["observation"], "api_test cross-system probe")

        # 6. same-system replacement
        g.reset(a, "api_test")
        _, err, _ = timed(g._request, "POST", "/step", {"run_id": run, "intervention": r_action},
                          idem_key=str(uuid.uuid4()), retry=False)
        out["old_run_refused_after_reset"] = err is not None
        out["old_run_error"] = err
        out["run_b"] = rb["run_id"]

        out["credits_spent"] = {a: budget0 - g.budget(a)}
        g.reconcile(a)
        g.reconcile(b)
    path = DATA / "api_semantics.json"
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
    if out["replay_charged"] or out["key_reuse_other_payload"] == "accepted_and_charged":
        print("\nWARNING: resends can double-charge -> resume policy must become 'abandon the run on an uncertain outcome'")
    if out["replacement_scope"] == "global":
        print("\nWARNING: run replacement is GLOBAL -> all paid runs must be serialized across systems")


if __name__ == "__main__":
    main()
