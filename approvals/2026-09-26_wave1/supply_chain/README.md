# W1-supply_chain: Wave-1 extension of the E103L long run

**Credits: 165 of a 175 cap.** The 10 unused credits go back to the reserve for wave 2.

**Parent run:** E103L `arnKyHiK6Tgn-sVPLBtO6slYoXmaRVYc`, starting at t1151.

**Seals:**

| Item | sha256 |
|---|---|
| `actions_sha256` | `c2e40b9fde6d659563c6acc60f6d0934c3dca660cc192b1ce19111bba997567e` |
| `forecast_sha256` (forecast.json) | `fe3a0662836080a671052e7d17c542fb2f52edb94a30cf87a5eac5a8228e92df` |
| forecast.py | `79398805337ade52b0e1b608750500042ced8597b599d0b33b793ab484c10aa2` |
| evaluate.py | `a48fa5db26b67b4d9af64d25539b69ff174e6e1cf45ce7f93f4e6a56bcf5a9e3` |
| Fallback actions | `30a3f47ae830b7e253b885afb6e74a192e2e1a6e1ea45e105bbae3fa417f1ad8` |

Check the seals with `bash shadow/run.sh reserve/wave1/supply_chain/verify_seal.py`. It printed `SEAL OK` at build time.

## Question

E103L ends in the middle of a loaded APRBS hold:

- order 61.2, lead_time_buy 0.08, mix 0.76, production 0.87, receiving 0.81, maintenance 0.26;
- order has been above 0 since t998, and this exact action since t1081;
- at t1150 the supplier is at **7.4 and falling 4.8/step**, shipments are 23.8 (IQR 0.15 over t1131-1150), and retail is 142 and falling 1.9/step.

The design keeps that action and asks three things:

1. Does the supplier stay at a hard 0, recover slowly, or return to the ~343 plateau? Where do shipments and retail sit late in a 213-step hold?
2. Does raising **receiving alone** to 1.5 raise loaded throughput?
3. After this 243-step load stops, how much does the system release, and how does the supplier refill?

These are the audit's three supply_chain priorities, refined against the evidence:

- **Sustained interior hold is the worst category.** The Round 4 scout puts 69% of the remaining S1 loss in loaded states. The interior hold's supplier is predicted at 348 against a true 147.
- **Which control sets loaded throughput.** Memo s2 lists the candidates as receiving, rush or transport. The scout's reserve design also asks this.
- **Post-stop backlog.** The scout puts 28% of the S1 loss after stops. Memo s1.5 and s8.4 cover the backlog.

The fourth audit item, maintenance vs idle pause, is deliberately *not* asked. See the last section.

## Schedule

| Block | k (t = 1150 + k) | t | Action | Serves |
|---|---|---|---|---|
| HOLD | 1-60 | 1151-1210 | The final E103L action, unchanged | D1 supplier regime, D2 throughput steadiness, D4 retail |
| RECV | 61-90 | 1211-1240 | Same action, receiving_effort 0.81 → 1.5 | D3 receiving vs throughput |
| REST | 91-165 | 1241-1315 | Reference action r (the order stops) | D5 release volume, D6 refill burst, triage of supply_chain_order0 |

**Extension-first.** Step 1 is the same action as t1150, so the 1-step continuation probe is already a paid step of the design. No new action transient starts at t1151. The mix step at t1081 has settled: shipments are flat over t1131-1150. The transient still running is the supplier drawdown, which the first 2-5 HOLD steps absorb.

Every action is either the E103L random-interior level or that level with one control moved to its r value, or r itself. All are inside the test distribution.

## Why these lengths answer the question

**HOLD, 60 steps.** At the recorded slope the supplier reaches its floor at k≈2. The block has to separate three recorded behaviours:

| Hypothesis | Recorded behaviour | What 60 steps allows |
|---|---|---|
| H_plat | Mix-0.25 hold at the same order: ≥300 by bottom+25, plateau 343.5 ± 3.1 from bottom+29 | The S_late window k41-60 is ≥10 steps past the plateau even if the bottom slips to k≈10 |
| H_soft | Interior hold: +1.55/step after the bottom | The slope window k21-60 gives about +62 units, twice the H_pin threshold |
| H_pin | The longest hard stockout ever recorded lasted 22 steps | 60 steps at 0 is 2.7 times that record |

Retail: with τ 54-97.5 (the two memo estimates), k41-60 is 35-60% of the way to R*. That separates H_leak (78-89) from the promoted chain's flat 159 and from the folders that forecast building (307-413).

The hold also gives a free wear check. Throughput must stay within ±2 of 23.79 over a 213-step load.

**RECV, 30 steps.** Two recorded facts set the length:

- the dead time is 3 steps;
- after the t1081 mix step, shipments dipped at +8 to +11 and reached their new level by +16 to +20.

So the measurement uses the last 15 steps (k76-90). The transport backlog is 700-2,000 units in every recorded drain (w01 table 2). That is more than 30 steps × 10/step, so a supplier stockout cannot cap the step.

**REST, 75 steps.** Three recorded facts set the length:

- after the 320-step interior hold, shipments were still 12/step at rest+60 (t421 stop, truncated);
- P1 drained in 59 steps after a 60-step load;
- the staircase ends about 10-15 steps after the 12-14/step plateau.

The supplier reaches the cap by rest+24 with the burst, or +31 without it. The supply_chain_order0 layer overrides to the cap from rest step 40, which gives 35 steps (k131-165) of layer-specific holdout.

## Hypotheses and predicted signatures

design.json has the full quantitative signatures and evidence files. Each existing folder's sealed forecast was run through the same metric code (work/w04_build.out).

| Metric (window) | Hypotheses and bands | st2 = l2v0 | l2v1 | l1v0 |
|---|---|---|---|---|
| S_late = mean supplier t1191-1210 | H_pin < 30 (template 0) · H_soft 30-300 with slope ≥ +0.8 (template 98) · H_mid 30-300 with slope < +0.8 · H_plat ≥ 300 (template 344) | 346.4 (H_plat) | 2.3 (H_pin) | 111.5, slope −0.65 (H_mid) |
| ship_drop = median shipments t1191-1210 − 23.786 | steady within ±2 · fall < −2 (supply limit or wear B) · rise > +2 (commitments C) | +2.9 | +3.4 | +8.4 |
| dship_recv = median t1226-1240 − median t1191-1210 | H_recv ≥ +4 · partial +2 to +4 · H_notrecv \|d\| < 2 · H_drive ≤ −2 | +1.21 | +0.88 | +3.21 |
| R_late = mean retail t1191-1210 (only if ship steady) | H_leak 30-125 (memo τ points 78 / 89) · H_flat 125-200 · H_build > 200 | 159.3 | 306.9 | 412.9 |
| drain_sum = Σ shipments t1241-1315 | D_sat ≤ 2,400 (recorded 700-1,995) · D_grow > 2,400 | 1,484 | 1,840 | 1,326 |
| refill3 = supplier t1243 (only if stocked out at t1236-1240) | H2_general 110-145 (order-80 bursts 126.4-127.2) · H2_scaled 30-60 (E102A 44.7) | not evaluated | 87.5 (other) | not evaluated |

Existing Shadow candidates that embody the alternatives were forecast unchanged: l2v1 (H_pin) and l1v0 (H_mid, retail building). Both are in-sample fits on E103L. Memo s6 records their out-of-run weaknesses, so they serve as hypothesis carriers, not as contenders. No folder forecasts H_leak or H_soft.

## Decision rules

design.json `decision_rule` holds the exact computations. evaluate.py implements them with no refitting.

**D1: supplier regime.** Every outcome builds a Round 6 loaded-supplier layer, supply_chain_loadstock, gated on S1/S2 with t1151-1240 as holdout. The outcome sets its form:

| Outcome | Form of supply_chain_loadstock |
|---|---|
| H_pin | Supplier held at 0 after the drawdown. The chain's loaded 346.4 is flagged in the long-hold stress suite. |
| H_soft | Slow post-bottom recovery. |
| H_mid | The measured low level. Wave 2 adds a second hold at another production effort. |
| H_plat | Keep the root's late level. Transient-only layer. |

**D2: throughput steadiness.**

| Outcome | Consequence |
|---|---|
| Steady | Evaluate D3 and D4. No wear contrast in wave 2. |
| Falling | Skip D3 and D4. Wave 2 runs the maintenance-vs-idle contrast. |
| Rising | Evaluate D3 but not D4. The throughput law gets a slow state. |

**D3: receiving.**

| Outcome | Consequence |
|---|---|
| H_recv | Build supply_chain_loadflow: a throughput law in receiving. |
| Partial | Build loadflow with the measured slope. Wave 2 runs a production step. |
| H_notrecv | No law. Wave 2 runs production and lead steps. |
| H_drive | Record a negative receiving term. Wave 2 runs a maintenance step. |

**D4: retail.**

| Outcome | Consequence |
|---|---|
| H_leak | Re-screen the Round 1 retail integrator (rejected for shipment-bias amplification), but only if D3 delivers loadflow. |
| H_flat | No build. |
| H_build | Flag the memo's sales law for review. No build. |
| < 30 | Record the leak rate. No build. |

**D5: release.**

| Outcome | Consequence |
|---|---|
| D_sat | Build supply_chain_poststop, a load-length-independent release template. |
| D_grow | No template. A backlog state is needed, and wave 2 finishes the drain. |
| Unfinished | Wave 2 opens with up to 40 r steps. |

**D6: refill burst.**

| Outcome | Consequence |
|---|---|
| H2_general | Build the scout's H2 refill-burst layer, generalised to any stockout stop. |
| H2_scaled | A 3-point law, built only if monotone. |
| Other | No build. |

**Triage.** If S_st2 − S_l2v0 < −0.02, flag supply_chain_order0.

## Holdout value

These 165 steps are the only data this system will ever have beyond t1150. Test episodes run 4,000 steps, sustained holds last 800-2,000 steps, and half the score is at t > 2000.

**HOLD** is the second-longest loaded hold ever recorded, at 213 steps. Only the 300-step interior hold is longer. Under the evidence templates, the promoted chain's supplier score over t1191-1210 is:

| Regime | Score |
|---|---|
| H_pin | 0.261 |
| H_soft | 0.330 |
| H_plat | 0.976 |

So this block decides whether the incumbent's loaded-supplier level is right late in a hold.

**Triage (pre-registered).** The metric is the mean over t1151-1315 and all three observables of 1/(1+|e|/σ), with the Production σ: shipments 16.401, supplier 122.299, retail 307.008. It compares best_public_st2 (l2v0 root + supply_chain_order0) with l2v0 (the previous public-verified version).

The two forecasts are identical except for the REST supplier, where the layer applies the cap clip and the cap override. So the predicted difference is +0.0033 (stockout stop) or +0.0041 (non-stockout stop), and it is ≥ 0 for any truth at or below the cap. No flag is expected; a flag would mean a runtime defect.

The layer's shipment/retail zeroing gate needs max(80, 1.5 × 243) = 365 order-0 steps. It cannot fire in a 75-step rest, so this design does not test it.

evaluate.py also reports per-block and per-observable scores for all four folders.

## Fallback (only if the continuation is refused)

The fallback runs from a fresh reset with no reroll, because y0 memory is ≤ 30 steps (memo s1.2 and s4).

| Block | t | Action |
|---|---|---|
| F0_HOLD | 1-80 | The same action. 20 extra steps absorb the reset transient. |
| F1_RECV | 81-110 | Receiving 1.5 |
| F2_REST | 111-165 | r |

It uses 165 credits and the same rules with shifted windows (evaluate.py `WIN['fallback']`). One difference: the ship_drop baseline is the run's own t21-40 median.

Compute its forecast at execution time from the reset's initial observation, before step 1 is sent:

```
bash shadow/run.sh reserve/wave1/supply_chain/forecast.py --fallback '<initial json>'
```

It uses the same four folders, asserts their hashes, and writes forecast_fallback.json. `work/fallback_forecast_census_median_ILLUSTRATIVE.json` only shows that this mode runs. It is not a seal.

Caveats:

- the fallback is a young load on an empty system, not a late-horizon one;
- there is no backlog at the stockout;
- the ship_drop baseline may still be building up at t21-40.

## Deliberately NOT asked

- **Maintenance vs idle pause** (the brief's mechanism B test):
  - there is no wear evidence: p throughput is the same fresh and after 550 and 936 steps;
  - a pause is confounded by the 35-75-step post-stop drain;
  - a decision-grade version needs about 180 steps (memo s7 steps 1-5).
  It becomes wave 2 only if D2 reads *falling*.
- **Rush (lead_time_buy) and production steps.** These run in wave 2 only if D3 reads *H_notrecv* or *partial*.
- **Mix.** The tail's own step (0.25 → 0.76 at t1081) already answers it at this baseline: shipments median 23.8 → 24.7 (w01).
- **Settled questions** (memo s7): equal orders in opposite production sequences, rush before vs after dispatch, y0 twins and r-rest replication.
- **Production 0 and receiving 0 corners.** These are untested (memo s2), but they are a separate question.
- **The full retail equilibrium.** τ ≈ 100 would need about 300 steps.
- **The order0 zeroing gate.** It is unreachable in this rest.

## Files

- `forecast.py`: builds the schedule and writes the sealed forecasts. It is deterministic; a rerun gives an identical sha.
- `forecast.json`: 4 folders × 165 rows.
- `design.json`: the design.
- `evaluate.py`: metrics, rules and triage for Saturday. Run `bash shadow/run.sh reserve/wave1/supply_chain/evaluate.py --log <jsonl>`.
- `build_design.py`: assembles design.json.
- `verify_seal.py`: checks the seals.
- `work/`:
  - `w01_evidence.py/.out`: loaded segments and stops.
  - `w02_models_hold.py/.out`: exploratory folder forecasts.
  - `w03_signatures.py/.out`: σ, bottoms, stockouts, refills, baselines.
  - `w04_build.out`: per-model metrics, templates, triage prediction.
  - `fallback_forecast_census_median_ILLUSTRATIVE.json`
