"""End-to-end Day-1 dry run against the fake gateway: API test -> census -> analyze -> pilots.

  .venv/bin/python tests/test_pipeline.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["GT_DATA_DIR"] = tempfile.mkdtemp(prefix="gt_pipe_data_")
os.environ["GT_STATIC_DIR"] = tempfile.mkdtemp(prefix="gt_pipe_static_")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

import httpx  # noqa: E402
import gw  # noqa: E402
from test_gw import FakeGateway  # noqa: E402

fake = FakeGateway()
gw.RETRY_BACKOFF = [0, 0, 0]
gw.DEFAULT_TRANSPORT = httpx.MockTransport(fake.handler)
gw.load_credentials = lambda: ("http://fake", "test")

import api_test  # noqa: E402
import census  # noqa: E402
import run_pilots  # noqa: E402
from kitmeta import SYSTEMS, load  # noqa: E402

sys.argv = ["api_test.py"]
api_test.main()
sem = json.loads((gw.DATA / "api_semantics.json").read_text())
assert sem["reset_same_key_same_run"] and sem["oob_refused"] and not sem["oob_charged"]
assert sem["replay_same_observation"] and not sem["replay_charged"]
assert sem["key_reuse_other_payload"] == "refused"
assert sem["replacement_scope"] == "per_system" and sem["old_run_refused_after_reset"]
assert sem["credits_spent"]["market"] == 2, sem["credits_spent"]
print("ok  api_test: 2 credits, all semantics recorded")

census.run(SYSTEMS, n=15, rate=1000)
census.analyze()
print("ok  census + analyze")

sys.argv = ["run_pilots.py"]
run_pilots.main()
meta = load()
with gw.Gateway() as g:
    for s in SYSTEMS:
        spent = 2000 - g.budget(s)
        expected = sum({"SLOW": (200, 60, 90), "MEDIUM": (100, 60, 120)}[meta[s]["prior_class"]])
        expected += 2 if s == "market" else 0
        assert spent == expected and spent <= 352, (s, spent, expected)
        g.reconcile(s)
        assert g.open_long_run(s) is None
print("ok  pilots for all 10: spend matches the plan, every system reconciles")
sys.argv = ["run_pilots.py"]
run_pilots.main()   # idempotent: nothing re-run
with gw.Gateway() as g:
    assert 2000 - g.budget("epidemic") == 350
print("ok  re-running pilots is a no-op")
print("PIPELINE DRY RUN PASSED")
