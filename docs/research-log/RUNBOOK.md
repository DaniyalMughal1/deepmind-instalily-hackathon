# Runbook (Day 1, Wed Sep 23)

Full strategy: [PLAN.md](PLAN.md). Everything below uses the Python 3.12 venv (`.venv/bin/python`).
Default `python3` on this machine is 3.14 — never use it for runtime checks.

## 0. One-time: credentials (you)
Download the gateway key from the portal workspace and create `~/.groundtruth.env` (outside the repo):
```
GROUNDTRUTH_GATEWAY_URL=$GROUNDTRUTH_GATEWAY_URL
GROUNDTRUTH_KEY=...
GEMMA_API_KEY=...
```

## 1. S1: persistence baseline for all 10 (you upload)
Already built and harness-checked: `subs/zips/PUBLIC_0923_1253_9b883d70.zip`.
Upload it in the portal → **Public development** tab, then record it:
```
.venv/bin/python src/ledger.py uploaded PUBLIC_0923_1253_9b883d70.zip
.venv/bin/python src/ledger.py scored PUBLIC_0923_1253_9b883d70.zip --system traffic --score 0.xxx --ok   # per system, when scores arrive
```

## 2. Free reconnaissance (0 credits)
```
.venv/bin/python src/gw.py status          # all 10 should show remaining=2000
.venv/bin/python src/gw.py fetch-static    # brief() + documents() -> static/<sys>/
```

## 3. API semantics test (≤2 credits on market)
```
.venv/bin/python src/api_test.py market ad_auction    # -> data/api_semantics.json
```
Stop and re-plan if it prints a WARNING (double-charging resends or GLOBAL run replacement).

## 4. Census (free)
```
.venv/bin/python src/census.py run --n 60
.venv/bin/python src/census.py analyze                # -> static/census_summary.json
```

## 5. Pilots (~3,080 credits: 4 SLOW × 350 + 6 × 280)
```
.venv/bin/python src/run_pilots.py --systems market   # first one: watch it
.venv/bin/python src/run_pilots.py                    # the other 9 (parallel only if per-system replacement)
.venv/bin/python src/gw.py status                     # reconcile everything
```
Crash mid-run? `.venv/bin/python src/gw.py resume <system> <run_id>` (no double charge).

## 6. Evening
S3 determinism test: re-upload the exact same persistence zip for ONE system (build with
`build/make.py --persistence --phase public --systems market`; the folder hash is identical).
Then `git add -A && git commit`, back up `data/`.

## Checks
```
.venv/bin/python tests/test_gw.py          # gateway wrapper vs fake server
.venv/bin/python tests/test_pipeline.py    # Day-1 end-to-end dry run vs fake server
.venv/bin/python build/harness.py <zip>    # pinned py3.12 + numpy 2.3.5/scipy 1.16.3/sklearn 1.7.2/joblib 1.5.2
```
