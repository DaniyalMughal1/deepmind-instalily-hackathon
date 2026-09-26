# Wave 1 reserve runbook (Saturday 2026-09-26)

The sealed designs in this folder are byte-identical ports from Shadow commit `5337c5d90d8ada68e3ef798b3b9f643a3adb0dbb` (tag `wave1-designs-sealed-2026-09-26`); evaluators and precedence sealed at `9e3841a` (tag `wave1-evaluators-sealed-2026-09-26`). MANIFEST.json holds every hash. The evaluators (`reserve/wave1/<system>/evaluate_w1.py`, plus `precedence.json`) run in Shadow after a one-way sync.

**Nothing below runs without the user's approval.** The approval covers the probe (§1). Wave 1 (§2–§3) continues only while every stop rule below stays green.

| System | Parent E103L run | Design | Credits | Remaining before → after | Fallback (credits) |
|---|---|---|---|---|---|
| epidemic | `KnF2Hv-k7IQUk7WPSllwZSvwJveUmQGm` | W1-epidemic | 130 | 200 → 70 | W1-epidemic-FB (129) |
| power_grid | `DA8rDoCANIcav3JhTFMGanMrXxyE7HNr` | W1-power_grid | 175 | 270 → 95 | W1-power_grid-fallback (174) |
| social_contagion | `yPghUeZYuJgS2Aaipp-tXKj5aTh0tHiS` | W1-social_contagion | 120 | 200 → 80 | W1-social_contagion-FB (85) |
| market | `egplHGfE15iAsTeOgDxQ6deuEa854OvP` | W1-market | 130 | 268 → 138 | W1-market-FB (170) |
| reservoir | `9AsXuHKf546Ms6dWmfriFJPCIE6f26ck` | W1-reservoir | 130 | 200 → 70 | W1-reservoir-FB (129) |
| wildlife | `jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF` | W1-wildlife | 130 | 200 → 70 | W1-wildlife-FB (130) |
| hospital_queue | `EY7Rg8zAuWKuEVcS3g0KSG-97l3l9eVC` | W1-hospital_queue | 150 | 270 → 120 | W1-hospital_queue-FB (165) |
| traffic | `hm6SHBb-9bGE-mRcZgwmCtNaUmm24XeC` | W1-traffic | 170 | 270 → 100 | W1-traffic-FB (170) |
| supply_chain | `arnKyHiK6Tgn-sVPLBtO6slYoXmaRVYc` | W1-supply_chain | 165 | 270 → 105 | W1-supply_chain-FB (165) |
| ad_auction | `-6j6lXrAQeVHJgFdyTpJSz2KnIqepoOb` | W1-ad_auction | 160 | 270 → 110 | W1-ad_auction-FB (90) |
| **Total** | | | **1460** | 2,418 → 958 | |

## 0. Preflight (free, read-only)

```bash
cd "<repo>" && git status --short && .venv/bin/python src/gw.py status
```

Expected:
- a clean tree;
- remaining as in the table;
- no `RECONCILE MISMATCH`;
- `OPEN LONG RUN` on all 10, with the ids above.

Anything else means STOP.

## 1. The probe (at most 1 credit)

```bash
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/epidemic/design.json --steps 1
```

- `EXTENSION REFUSED ...` means 0 were charged and the refusal is logged. The run is closed. Probe the other nine the same way (a refusal costs 0) to learn whether the closure is global, then go to §4.
- One step answered: sealed epidemic DR0 says `daily_cases` in [57.5, 67.5] means PROCEED. Outside that band means STOP and ask the user.

## 2. Probes for the other nine (1 credit each; each is step 1 of that system's own design)

**Gate (met 2026-09-26 06:40):** every system's evaluator, probe rule and precedence rulings are independently verified and sealed: Shadow `9e3841a`, tag `wave1-evaluators-sealed-2026-09-26`; hashes in MANIFEST.json. All 10 evaluators accept gw-produced segments (integration check).

```bash
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/power_grid/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/social_contagion/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/market/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/reservoir/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/wildlife/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/hospital_queue/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/traffic/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/supply_chain/design.json --steps 1
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/ad_auction/design.json --steps 1
.venv/bin/python src/gw.py status
git add data/reserve && git commit -m "Wave 1 probes: 1 continuation step per system"
bash <shadow-lab>/shadow/sync_from_production.sh
cd <shadow-lab>
bash shadow/run.sh reserve/wave1/epidemic/evaluate_w1.py --probe --log data/reserve/epidemic/KnF2Hv-k7IQUk7WPSllwZSvwJveUmQGm.W1-epidemic.jsonl
bash shadow/run.sh reserve/wave1/power_grid/evaluate_w1.py --probe --log data/reserve/power_grid/DA8rDoCANIcav3JhTFMGanMrXxyE7HNr.W1-power_grid.jsonl
bash shadow/run.sh reserve/wave1/social_contagion/evaluate_w1.py --probe --log data/reserve/social_contagion/yPghUeZYuJgS2Aaipp-tXKj5aTh0tHiS.W1-social_contagion.jsonl
bash shadow/run.sh reserve/wave1/market/evaluate_w1.py --probe --log data/reserve/market/egplHGfE15iAsTeOgDxQ6deuEa854OvP.W1-market.jsonl
bash shadow/run.sh reserve/wave1/reservoir/evaluate_w1.py --probe --log data/reserve/reservoir/9AsXuHKf546Ms6dWmfriFJPCIE6f26ck.W1-reservoir.jsonl
bash shadow/run.sh reserve/wave1/wildlife/evaluate_w1.py --probe --log data/reserve/wildlife/jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF.W1-wildlife.jsonl
bash shadow/run.sh reserve/wave1/hospital_queue/evaluate_w1.py --probe --log data/reserve/hospital_queue/EY7Rg8zAuWKuEVcS3g0KSG-97l3l9eVC.W1-hospital_queue.jsonl
bash shadow/run.sh reserve/wave1/traffic/evaluate_w1.py --probe --log data/reserve/traffic/hm6SHBb-9bGE-mRcZgwmCtNaUmm24XeC.W1-traffic.jsonl
bash shadow/run.sh reserve/wave1/supply_chain/evaluate_w1.py --probe --log data/reserve/supply_chain/arnKyHiK6Tgn-sVPLBtO6slYoXmaRVYc.W1-supply_chain.jsonl
bash shadow/run.sh reserve/wave1/ad_auction/evaluate_w1.py --probe --log data/reserve/ad_auction/-6j6lXrAQeVHJgFdyTpJSz2KnIqepoOb.W1-ad_auction.jsonl
```

A system whose probe returns anything other than `PROCEED` is not continued: `STOP`, `INVALID`, or a refused row. Read its `details`/`reasons` and ask the user.

## 3. Full extensions (PROCEED systems only; each resumes at t=1152; one lock per system)

```bash
cd "<repo>"
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/epidemic/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/power_grid/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/social_contagion/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/market/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/reservoir/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/wildlife/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/hospital_queue/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/traffic/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/supply_chain/design.json
.venv/bin/python src/gw.py extend approvals/2026-09-26_wave1/ad_auction/design.json
.venv/bin/python src/gw.py status
git add data/reserve && git commit -m "Wave 1 extensions"
bash <shadow-lab>/shadow/sync_from_production.sh
cd <shadow-lab>
bash shadow/run.sh reserve/wave1/epidemic/evaluate_w1.py --log data/reserve/epidemic/KnF2Hv-k7IQUk7WPSllwZSvwJveUmQGm.W1-epidemic.jsonl --out reserve/wave1/epidemic/RESULT_W1.json
bash shadow/run.sh reserve/wave1/power_grid/evaluate_w1.py --log data/reserve/power_grid/DA8rDoCANIcav3JhTFMGanMrXxyE7HNr.W1-power_grid.jsonl --out reserve/wave1/power_grid/RESULT_W1.json
bash shadow/run.sh reserve/wave1/social_contagion/evaluate_w1.py --log data/reserve/social_contagion/yPghUeZYuJgS2Aaipp-tXKj5aTh0tHiS.W1-social_contagion.jsonl --out reserve/wave1/social_contagion/RESULT_W1.json
bash shadow/run.sh reserve/wave1/market/evaluate_w1.py --log data/reserve/market/egplHGfE15iAsTeOgDxQ6deuEa854OvP.W1-market.jsonl --out reserve/wave1/market/RESULT_W1.json
bash shadow/run.sh reserve/wave1/reservoir/evaluate_w1.py --log data/reserve/reservoir/9AsXuHKf546Ms6dWmfriFJPCIE6f26ck.W1-reservoir.jsonl --out reserve/wave1/reservoir/RESULT_W1.json
bash shadow/run.sh reserve/wave1/wildlife/evaluate_w1.py --log data/reserve/wildlife/jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF.W1-wildlife.jsonl --out reserve/wave1/wildlife/RESULT_W1.json
bash shadow/run.sh reserve/wave1/hospital_queue/evaluate_w1.py --log data/reserve/hospital_queue/EY7Rg8zAuWKuEVcS3g0KSG-97l3l9eVC.W1-hospital_queue.jsonl --out reserve/wave1/hospital_queue/RESULT_W1.json
bash shadow/run.sh reserve/wave1/traffic/evaluate_w1.py --log data/reserve/traffic/hm6SHBb-9bGE-mRcZgwmCtNaUmm24XeC.W1-traffic.jsonl --out reserve/wave1/traffic/RESULT_W1.json
bash shadow/run.sh reserve/wave1/supply_chain/evaluate_w1.py --log data/reserve/supply_chain/arnKyHiK6Tgn-sVPLBtO6slYoXmaRVYc.W1-supply_chain.jsonl --out reserve/wave1/supply_chain/RESULT_W1.json
bash shadow/run.sh reserve/wave1/ad_auction/evaluate_w1.py --log data/reserve/ad_auction/-6j6lXrAQeVHJgFdyTpJSz2KnIqepoOb.W1-ad_auction.jsonl --out reserve/wave1/ad_auction/RESULT_W1.json
```

Apply each `RESULT_W1.json` together with that system's sealed `precedence.json`, mechanically. The result is the Round 6 list:
- builds (at most one layer per system);
- triage flags;
- wave-2 designs.

No rule, threshold or precedence is re-read after the data.

## 4. Fallback (only for a system whose extension was REFUSED)

```bash
.venv/bin/python src/gw.py release-long-run <system> <parent_run_id>
.venv/bin/python src/gw.py run-design approvals/2026-09-26_wave1/<system>/fallback.json
```

Before any fallback spends a credit, its fallback evaluator must be sealed in Shadow. The execution-time forecast comes from the reset's initial observation with the sealed model folders; the fallback decision rules are those in design.json `fallback_fresh_reset`. Those evaluators do not exist yet; building them takes about 45 minutes, and a refusal gives no information about the dynamics.

## Stop rules

Stop, report and ask on any of:
- `RECONCILE FAIL`;
- `WAL gap`;
- an HTTP error other than a logged refusal;
- a probe other than PROCEED;
- an evaluator `INVALID`;
- a refusal after a successful probe;
- any spend that differs from the table.
