# Wave 2 reserve runbook

**Nothing in this runbook runs without the user's explicit approval of the first paid step.** Each system is approved separately.

The design files in this folder are byte-identical ports from Shadow commit `9c98946`, tag `wave2-designs-sealed-2026-09-26`:
- `MANIFEST_shadow.json` records every sha256, the ranking and the allocation;
- `PROTOCOL_shadow.md` holds the rules.

The evaluators (`reserve/wave2/<system>/evaluate_w2.py`) run in Shadow after a one-way sync.

| Rank | System | Mode | Credits | Remaining before → after | Needs approval of |
|---|---|---|---|---|---|
| 1 | traffic | 3 fresh resets (L 33, C 33, P 34) | 100 | 100 → 0 | release-long-run; replacing the W1 pick W2_lane075 |
| 2 | ad_auction | extension from t1311 | 60 | 110 → 50 | throttle ahead of the PR07 order if DR_BUILD fires |
| 3 | power_grid | extension from t1326 | 95 | 95 → 0 | power_grid meeting the "new high-value question" bar |
| 4 | hospital_queue | extension from t1301 | 120 | 120 → 0 | "genuinely new mechanism"; replacing the W1 rule-8 hold |
| 5 | wildlife | extension from t1281 | 70 | 70 → 0 | none beyond the paid step |
| 6 | social_contagion | fresh reset, reroll to the E102 box | 80 | 80 → 0 | release-long-run; replacing W2-dose (the bridge-0.8 question is abandoned) |
| 7 | supply_chain | extension from t1316 | 105 | 105 → 0 | none beyond the paid step |
| – | reservoir, market, epidemic | SKIP | 0 | 70 / 138 / 70 kept | – |
| | **Total** | | **630** | 958 → 328 | |

## 0. Preflight (free, read-only)

```bash
cd "<repo>" && git status --short && .venv/bin/python src/gw.py status
```

Expected:
- a clean tree;
- remaining credits: ad_auction 110, epidemic 70, hospital_queue 120, market 138, power_grid 95, reservoir 70, social_contagion 80, supply_chain 105, traffic 100, wildlife 70;
- no `RECONCILE MISMATCH`;
- `OPEN LONG RUN` on all 10.

Anything else: STOP.

## 1. Extensions: a 1-step probe first (1 credit each; step 1 of each system's own design)

```bash
.venv/bin/python src/gw.py extend approvals/2026-09-27_wave2/ad_auction/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-27_wave2/power_grid/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-27_wave2/hospital_queue/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-27_wave2/wildlife/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-27_wave2/supply_chain/design.json --steps 1
```

Probe rules (sealed; the printed first observation is enough to apply them):

| System | PROCEED if | Authoritative check |
|---|---|---|
| ad_auction | conversions ≥ 1.5. Every reset reads 0.0. | evaluator DR0 |
| power_grid | load in [90, 104] | `evaluate_w2.py --probe` |
| hospital_queue | \|queue − 156.96\| ≤ 40 and \|wait − 42.31\| ≤ 20, against t1300 | `evaluate_w2.py --probe` |
| wildlife | predators in [1.5, 3.0] and \|prey − prey(1280)\| ≤ 25 per region, with prey(1280) = 49.18 / 35.06 | evaluator continuity check |
| supply_chain | shipments < 3, supplier in [270, 335], retail < 20 | `evaluate_w2.py --probe` |

- `EXTENSION REFUSED` or a probe failure means STOP and ask the user. The sealed fallbacks for ad_auction and power_grid are **never** run automatically, because they need a guard release.
- Otherwise, send the rest of each design (same commands without `--steps`).

## 2. Fresh resets (only after the user approves releasing E103L on that system)

```bash
.venv/bin/python src/gw.py release-long-run traffic hm6SHBb-9bGE-mRcZgwmCtNaUmm24XeC
.venv/bin/python src/gw.py run-design approvals/2026-09-27_wave2/traffic/design_L.json
.venv/bin/python src/gw.py run-design approvals/2026-09-27_wave2/traffic/design_C.json
.venv/bin/python src/gw.py run-design approvals/2026-09-27_wave2/traffic/design_P.json
.venv/bin/python src/gw.py release-long-run social_contagion yPghUeZYuJgS2Aaipp-tXKj5aTh0tHiS
.venv/bin/python src/gw.py run-design approvals/2026-09-27_wave2/social_contagion/design.json
```

- Each design_id runs once; a crashed run is finished with `gw.py resume`, never rerun.
- For social_contagion, if the reroll is refused outright (0 credits spent), re-issue the same design once, unchanged.

## 3. Record, sync, evaluate (free)

```bash
.venv/bin/python src/gw.py status
git add data/reserve && git commit -m "Wave 2 reserve data"
bash <shadow-lab>/shadow/sync_from_production.sh
cd <shadow-lab>
bash shadow/run.sh reserve/wave2/ad_auction/evaluate_w2.py --log data/reserve/ad_auction/-6j6lXrAQeVHJgFdyTpJSz2KnIqepoOb.W2-ad_auction.jsonl --out reserve/wave2/ad_auction/RESULT_W2.json
bash shadow/run.sh reserve/wave2/power_grid/evaluate_w2.py --log data/reserve/power_grid/DA8rDoCANIcav3JhTFMGanMrXxyE7HNr.W2-power_grid.jsonl --out reserve/wave2/power_grid/RESULT_W2.json
bash shadow/run.sh reserve/wave2/hospital_queue/evaluate_w2.py --log data/reserve/hospital_queue/EY7Rg8zAuWKuEVcS3g0KSG-97l3l9eVC.W2-hospital_queue.jsonl --out reserve/wave2/hospital_queue/RESULT_W2.json
bash shadow/run.sh reserve/wave2/wildlife/evaluate_w2.py --log data/reserve/wildlife/jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF.W2-wildlife.jsonl --out reserve/wave2/wildlife/RESULT_W2.json
bash shadow/run.sh reserve/wave2/supply_chain/evaluate_w2.py --log data/reserve/supply_chain/arnKyHiK6Tgn-sVPLBtO6slYoXmaRVYc.W2-supply_chain.jsonl --out reserve/wave2/supply_chain/RESULT_W2.json
# fresh-reset logs are data/reserve/<system>/<new_run_id>.jsonl; find each by its header exp_id:
L=$(grep -l '"exp_id": "W2-traffic-L"' data/reserve/traffic/*.jsonl); C=$(grep -l '"exp_id": "W2-traffic-C"' data/reserve/traffic/*.jsonl); P=$(grep -l '"exp_id": "W2-traffic-P"' data/reserve/traffic/*.jsonl)
bash shadow/run.sh reserve/wave2/traffic/evaluate_w2.py --log-L "$L" --log-C "$C" --log-P "$P" --out reserve/wave2/traffic/RESULT_W2.json
S=$(grep -l '"exp_id": "W2-social_contagion"' data/reserve/social_contagion/*.jsonl)
bash shadow/run.sh reserve/wave2/social_contagion/evaluate_w2.py --log "$S" --out reserve/wave2/social_contagion/RESULT_W2.json
python3 structure/r6/sat/seal.py "Wave-2 results (sealed evaluators, applied mechanically)" reserve/wave2 --tag wave2-results-2026-09-27
```

Each `RESULT_W2.json` names that system's single Round-7 candidate, or none. The mapping is the sealed one; nothing is re-read after the data.

## Stop rules

Stop, report and ask on any of:
- `RECONCILE FAIL`;
- a WAL gap;
- an HTTP error other than a logged refusal;
- a probe other than PROCEED;
- an evaluator `INVALID`;
- a refusal after a successful probe;
- any spend that differs from the table.
