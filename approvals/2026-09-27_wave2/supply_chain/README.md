# W2-supply_chain: what actually controls the slow loaded recovery (revision v2)

**Recommendation: RUN, 105 of 105 credits, as an EXTENSION of E103L (no reset). Nothing has been sent. The main session seals this design after review.**

This is revision v2, written after the adversarial review (`review/`). The schedule and `actions_sha256` have not changed. The changes are in the evaluator, the hypothesis set, the V1 build conditions, the V1 domain, the counter-evidence and the upside numbers. The reviewed v1 files are kept unchanged in `prev_v1/`. See "Review response" at the end.

Treat this experiment as **mechanism resolution**. A Round-7 candidate is unlikely: P(V1) is about 0.2, and P(built and gated by Sun 20:00 | resolved) is about 0.09.

## Files

| File | sha256 |
|---|---|
| design.json | `43895154718c275f148a8728f03fe40cf8f229f7081b53de2131ab040151aa8f` |
| forecast.json | `4ca83ca7b3c0e65248d95ca71036652b3d3a450a36d2ae35bcf7e7e355ffe308` |
| evaluate_w2.py | `b1b7c79ecd7ce6b91adbfbe88a9d6344ca00068934d0fa61180c70c6adc54aae` |
| w2sim.py | `1b47a668bcb0fa13ad425a42fe12f21583bf48db51b7db52f7ccd307ced93963` |
| forecast_w2.py | `1b91bfb53ebd73392dcd2c2ae19fdcc381c9ef1d77940a1173a2cd159acf6762` |
| make_design.py | `4de1072c4c5351bece8480385154e1cc65741aae10ab5c8c480db2c8acb4b35e` |
| selftest_w2.py | `efc944a0a57c4e99ce0733cb26deb84e6b4b66b4c0ba6f5eb49c00b36d657d8c` |
| selftest.json | `06dbbcd0a94fa448e0005ead57e3fd2ae63be70a2082de7431677130f7cfc253` |

- `actions_sha256` = `eb6a36f9a548eb1914a204bd8fcb794264fc59b235ea55f514269e6b3953e7ae` (unchanged; gateway canonicalisation, recomputed and asserted in make_design.py).
- Rebuild order (every step through `bash shadow/run.sh`): `forecast_w2.py` → `make_design.py` → `selftest_w2.py`. All deterministic with fixed seeds.
- Exploratory work in `work/`:
  - x01, x03: segments and balance;
  - x02: trajectories;
  - x04: exposure;
  - x05: throughput law;
  - x06, x07: upside;
  - **x08: counter-evidence (new);**
  - **x09: upside in the sealed domain D2 (new).**
- `work/x07_upside_domain.json` was stale: it came from the unrestricted run and disagreed with the README. It has been renamed `x07_upside_domain.STALE_no_domain_restriction.json`.

## The zero-credit finding, and the evidence against it

**1. Supplier balance.** On post-bottom loaded recoveries, supplier slope + mean shipments is close to constant (work/x03):

| Case | Balance |
|---|---|
| APRBS t997 | 35.65 |
| W1 t1080 | 38.23 |
| E102A | 35.16 |
| E102B | 33.82 |
| Interior hold (after the bottom) | 36.26 |

So P0 = 35.71 (mean of the four non-interior cases) and dS/dt ≈ P0 − T after the bottom.

**2. The min-of-capacities law L_min.** T = min(55.95·receiving, 27.45·production). It fits **8 chosen points** within 0.7 units (LOO within 0.72): p, t480, t503, t716, three APRBS holds, and the interior. **t531 and E102 contradict it** (see below).

**Counter-evidence** (all recomputed in work/x08_counterevidence.json):

1. **t531** (production 1.35, receiving 0.70, lead 0.44, maintenance 0.30, order 56; T_hat 37.06 > P0). This is the operating region the pinned-regime exposure comes from.
   - Observed shipments alternate 32-37: mean 34.33 and median 34.35 over k11-20, 2.7 below L_min.
   - The supplier did **not** pin. It fell from 305 to 209.8 over 16 steps (about −6/step, implied inflow about 28, a drawdown phase), then rose at +11.5/step over the last 4 steps. The hold ended at 20 steps.
   - This is direct in-data evidence for H_satP0 / H_pin_weak (T saturating near P0) over L_min.
2. **The interior "production-limited" T of 34.75 is a mean with spikes.** Mean 34.80, median 30.61. The base between spikes is 30.71, which sits in H_sat's range. A spike of about +17 (mean 47.5) comes **every 4th step** (24% of rows; the reviewer's "every 12" came from a 3-step print stride). So CP = 27.45 rests on the spikes. On the base value, the interior agrees with saturation at about 30.
3. **The inflow is not fixed at low production.** The two E102 production-0.5 blocks have identical controls (lead 1.0, maintenance 1.0, order 40) and both sat pinned:
   - E102A: shipments 34.3;
   - E102B: shipments 15.5.

   So the pinned inflow differed by 19 at the same action and depends on history. The fixed-P0 balance is at best a post-bottom, loaded-APRBS regularity.
4. **The balance switches during the interior hold.** Drawdown and recovery happen at the same T (34.9 vs 34.7), but the implied P is 32.67 over the 150-step drawdown and 36.26 after the bottom (t271). A fixed P0 does not explain the drawdown phase, or the bottom timing of 35, 69 and 150 steps in the three recorded cases. **Out of scope** for this design (see (3)).

**Disclosure.** L_min was chosen after viewing every recorded loaded trajectory. The only real test is out of run, and W2 is that test.

## (1) Exact credits

- **105 credits**: k1-105 = t1316-1420.
- cap: 105.
- supply_chain credits remaining afterwards: **0**.
- The first step (k1) is sent as a probe; k2-105 go only on PROCEED.

## (2) Exact intervention schedule

EXTENSION of `arnKyHiK6Tgn-sVPLBtO6slYoXmaRVYc` (E103L), start_t 1316. The full per-step list is in design.json `actions`.

| Block | k | t | Steps | Action |
|---|---|---|---|---|
| A_onset | 1-45 | 1316-1360 | 45 | Exact E103L t998 action (header actions[997]): order_quantity 61.20672918856144, lead_time_buy 0.08113495446741581, product_mix 0.24501261953264475, production_effort 0.8709294777363539, receiving_effort 0.8102028211578727, maintenance 0.256053882651031 |
| B_prod15 | 46-75 | 1361-1390 | 30 | A with production_effort = 1.5 |
| C_lead10 | 76-105 | 1391-1420 | 30 | B with lead_time_buy = 1.0 |

Each block differs from the previous one in exactly one control. All values are inside the asserted bounds: order [0, 80], lead [0, 1], mix [0, 1], production [0, 1.5], receiving [0, 1.5], maintenance [0, 1].

## (3) The unresolved mechanism

Why did one loaded hold (the interior) recover slowly at 1.76/step while the APRBS holds recovered at +12/step? The specific question is whether the recovery rate is P0 − T and what sets T. Production 1.5 at the APRBS point separates four readings:

- L_min: T goes to 41 > P0, the recovery reverses and the supplier pins.
- Saturation near P0 (t531-like, about 34): a slow recovery, reproducing the interior out of run.
- Saturation below P0 (E102-like, about 30).
- No production effect.

Lead 1.0 then tests E102's lead-cap reading.

**Out of scope:** what ends a drawdown phase and when the bottom comes (35/69/150 steps), and why pinned inflow depends on history (E102A vs E102B).

## (4) Competing hypotheses (sealed in design.json)

| ID | Hypothesis |
|---|---|
| H_min_leadnull | Fixed-P0 balance plus L_min. Production 1.5 gives T 41.2 > P0: the supplier declines and pins. Lead has no effect. |
| H_min_leadcap | B as above. Lead 1.0 caps T at about 28-31 (E102). |
| **H_pin_weak** (new) | T is pushed above P0 but well below L_min (about 36-37.3). The L_min magnitude is falsified. |
| **H_satP0** (new) | T rises to about P0 and saturates (about 33-35.5). The balance holds and the recovery is slow: the interior's slow recovery reproduced out of run. |
| H_sat | T saturates below P0 (about 28-32, E102-like). |
| H_pnull | Production does not set T here. |
| H_inflow | Production raises the inflow itself: P_hat ≥ P0 + 5. |

Robustness variant, selftest only: **H_min_slow**, which is L_min with a 15-30-step ramp.

## (5) Sealed predictions

Values are p50 [p5, p95] from 400 noise-free w2sim draws per hypothesis (forecast.json).

**Metric windows:**
- T_A: mean shipments k16-35.
- T_B: mean shipments k61-75.
- slope_B: OLS slope of the supplier on k over **k54-75**, rows with 5 < S < 320, at least 6 rows (fallback k50-75 with at least 4 rows).
- ship_SB and ship_SB_med: mean and median shipments on those slope rows.
- P_hat_B = slope_B + ship_SB.
- ramp_B = median shipments k69-75 − median shipments k61-67.
- T_C: mean shipments k91-105.
- S_C_min: minimum supplier over k91-105.
- slope_C: supplier slope over k84-105.

**Common to all hypotheses:** the A block replicates the twin, with k_bot 35 [30, 41] and T_A 23.9 [23.2, 24.5]. The recorded twin scores k_bot 36, S_bot 24.2, S_k45 120.1, T_A 24.21.

| Hypothesis | T_B | slope_B | ship_SB_med | P_hat_B | C block | Verdict |
|---|---|---|---|---|---|---|
| H_min_leadnull | 40.45 [34.8, 42.49] | −5.66 [−14.23, −2.86] | 41.35 [39.68, 45.3] | 35.76 [31.96, 38.96] | S_C_min 0.0 [0, 78]; T_C 35.73 [33.0, 40.6]; slope_C −4.3 | V1 (C_PCAP / C_DECL) |
| H_min_leadcap | 40.48 [34.87, 42.49] | −5.62 [−14.54, −2.59] | 41.29 [39.66, 48.08] | 35.8 | T_C 29.55 [28.26, 30.78]; slope_C +5.94 [3.34, 8.64] | V1 (C_LEADCAP) |
| H_pin_weak | 36.6 [36.03, 37.23] | −0.91 [−3.8, 1.77] | 36.62 [36.05, 37.26] | 35.94 [33.35, 38.74] | – | V1x or V2b |
| H_satP0 | 34.13 [33.09, 35.33] | +1.41 [−1.4, 4.4] | 34.15 [33.08, 35.37] | 36.12 [33.15, 39.18] | – | V2b |
| H_sat | 30.02 [28.26, 31.74] | +5.24 [2.14, 8.92] | 29.89 [28.0, 31.75] | 36.17 [33.55, 39.44] | – | V2 |
| H_pnull | 23.99 [22.43, 25.4] | +10.78 [7.03, 14.09] | 24.04 | 36.15 | – | V3 |
| H_inflow | 41.29 [39.71, 42.69] | +13.29 [4.65, 26.25] | 40.6 | 53.84 [47.4, 61.09] | – | V4 |

**Incumbent st2** runs open loop through all 1,420 actions (every row is in forecast.json). On W2 it predicts no drawdown (supplier 300.5, then 353), with T_A 9.9, T_B 16.9 and T_C 20.8. Under the sealed rules that trajectory classifies as B_UNSETTLED, so V5.

## Decision rules (evaluate_w2.py, mechanical)

**Probe and validity.**
- **R0 probe:** k1 must show shipments < 3, supplier in [270, 335] and retail < 20. Otherwise STOP.
- **R1 INVALID** on any of: a header, sha or start_t mismatch; a gap; a non-finite value; fewer than 105 rows; a failed continuity check; **an ok row without a sent row (new)**; or a sent action that differs from the schedule.
- **R2 reload:** k_bot ≤ 42 and S_k45 ≥ S_bot + 30. Otherwise V0.

**R3 B class** (the first match wins):

| # | Class | Condition |
|---|---|---|
| 1 | B_MIN | T_B ≥ 33 and slope_B ≤ −1.5 |
| 2 | B_INFLOW | T_B ≥ 33 and ((slope_B ≥ +1.5 **and P_hat_B ≥ 40.71**) or (no slope window and the supplier reaches 320 by k60)) |
| 3 | **B_UNSETTLED** | ramp_B > 1.5 (throughput still rising) |
| 4 | **B_BALSLOW** | T_B ≥ 33, slope_B > −1.5 and \|P_hat_B − 35.71\| ≤ 5 |
| 5 | B_NULL | \|T_B − T_A\| < 2.5 |
| 6 | B_LOWER | T_B − T_A ≤ −2.5 |
| 7 | B_SAT | T_B < 33 and slope_B > −1.5 |
| 8 | B_AMBIG | anything else |

**R4 balance:** \|P_hat − 35.71\| ≤ 5.

**R4b C class after B_MIN:**
- C_PCAP: S_C_min < 5 and \|T_C − 35.71\| ≤ 3.5.
- C_LEADCAP: T_C ≤ 32.21 and slope_C ≥ 1.5.
- C_DECL: slope_C ≤ −1.5, \|T_C − T_B\| < 2.5 and balance_C.

**R5 verdict:**

| Verdict | Condition | Consequence |
|---|---|---|
| V0 | not A_ok | No candidate |
| **V1** | B_MIN, balance_B, **ship_SB_med ≥ 37.5** (within about 9% of 41.2), and C in {PCAP, LEADCAP, DECL} | **BUILD** |
| **V1x** (new) | B_MIN, balance_B, settled, ship_SB_med < 37.5 | No candidate. Pinned direction exists, L_min magnitude falsified. |
| V2 | B_SAT | No candidate. Production saturates below P0. |
| **V2b** (new) | B_BALSLOW | No candidate. Balance confirmed; T rises to about P0 and saturates; slow recovery reproduced; no pinned regime at production 1.5. |
| V3 | B_NULL or B_LOWER | No candidate |
| V4 | B_INFLOW | No candidate |
| V5 | anything else (including B_UNSETTLED and B_AMBIG) | No candidate |

## (6) Candidate under each outcome

At most one candidate, and only under **V1**.

**supply_chain_loadbalance** is one layer after supply_chain_order0 on the frozen st2 chain (l2v0 root + order0, runtime l2st).

- **Scope:** late loaded holds, at least 40 steps after the last action change, inside the **sealed domain D2**:
  - production ≥ 0.85;
  - receiving ≥ 0.35;
  - order ≥ 40;
  - **maintenance ≤ 0.5** (the validated span; E102 at maintenance 1.0 has a −11.5 residual);
  - **lead ≤ 1.0 if C_PCAP or C_DECL cleared lead 1.0; lead ≤ 0.6 with no lead term if C_LEADCAP fired.**

  The layer is **byte-identical to st2 outside D2**.
- **Shipments:** T_hat = min(CR·receiving, CP·production), capped at P0 while the supplier is empty.
- **Supplier:** the balance path P0 − T_hat, clipped to [0, the root plateau]. It pins at 0 where T_hat ≥ P0 and is otherwise unchanged from the root.
- **Fitting:** CR, CP and P0 are fold medians on data/runs (G0). The deployment fit adds W1 and W2 rows (G1).
- **Gate:** the gate cannot see the pinned regime, so W2 blocks B and C are the out-of-run evidence (as for market st6). The V1 magnitude check ensures the deployed T_hat is one that W2 did not contradict.

**Every other verdict builds nothing** and records its answer:
- V1x: ship_SB_med recorded.
- V2 and V2b: the slow-recovery mechanism, which answers the user's question.
- V3 and V4: recorded.
- V5 and V0: ambiguous or reload failed.

## (7) Expected public upside of the V1 candidate

**Exposure** comes from synthetic bank v1 (48 core schedules) with the st2 runtime (work/x09, domain D2):

| Share of scored steps | lead ≤ 0.6 | lead ≤ 1.0 |
|---|---|---|
| Late loaded in D2 | 5.6% | 6.1% |
| Pinned regime (T_hat ≥ P0; st2 supplier median 344.3) | 1.0% | 1.2% |
| Slow regime | 1.45% | 1.6% |
| Fast regime | 3.1% | 3.3% |

**Upper-bound gain on the mean score, if the law were exact:**

| Source | lead ≤ 0.6 | lead ≤ 1.0 |
|---|---|---|
| Supplier, pinned | +0.0025 | +0.0030 |
| Shipments, pinned | +0.0013 | +0.0016 |
| Shipments, slow | +0.0018 | +0.0020 |
| Shipments, fast | +0.0018 | +0.0018 |
| **Total** | **+0.0074** | **+0.0084** |

The "fast" term is the least supported: st2 is already within a median of 2.5-2.75 units there, and a sign error is plausible. Without it the totals are **+0.0056 / +0.0066**.

**Discounts:**
- capture about 0.4 (judgment): drawdown phases before the pin, t531-type saturation inside D2, and balance approximations;
- public/S1 ratio 0.6-1.5.

**Conditional on V1:**
- central **+0.0025** (judgment);
- range −0.006 to +0.008;
- **P(paired public gain ≥ +0.005) ≈ 0.2**.

The downside is the power_grid_tcl pattern: a pinned supplier predicted in holds where the truth stays up.

**P(V1) ≈ 0.2** (judgment, down from 0.4). t531 and the interior's base T of 30.7 both point to saturation near or below P0, and V1 now also needs the magnitude check. **Unconditional ≈ +0.0005.**

## (8) Probability of resolving the ambiguity

**Selftest** (selftest.json): 250 Gaussian-noise draws plus 100 stress draws per hypothesis, using noise estimated from data (supplier σ 1.02, shipments σ 0.30 at T 24, scaled with level). Stress adds 12-step spikes of +8..17 and t3 noise.

| Hypothesis | Correct (normal) | Correct (stress) |
|---|---|---|
| H_min_leadnull (V1 and C_PCAP/C_DECL) | 0.920 | 0.91 |
| H_min_leadcap (V1 and C_LEADCAP) | 0.916 | 0.88 |
| H_pin_weak (V1x or V2b) | 0.920 | 0.95 |
| H_satP0 (V2b) | 0.860 | 0.78 |
| H_sat (V2) | 0.972 | 0.90 |
| H_pnull (V3) | 0.956 | 0.93 |
| H_inflow (V4) | 0.968 | 0.94 |
| **Mean** | **0.930** | **0.899** |

- For H_min, correct includes the right C class. Every V1 draw of H_min_leadnull had C_PCAP or C_DECL, and every V1 draw of H_min_leadcap had C_LEADCAP (the C-by-verdict table is in selftest.json).
- Errors are mostly V0 (about 3-4%, late reload). H_satP0 also goes to V1x in 6-20% of draws (no build either way). H_pin_weak goes to a wrong V1 in 2 of 250 normal and 1 of 100 stress draws.
- INVALID works on 11 malformed cases, including a missing sent row. The probe gives PROCEED and STOP correctly. Output is deterministic.

**Adversarial cases** (the reviewer's r04 set re-run on v2, 200 normal + 200 stress draws each; `adversarial_v2` in selftest.json). "Forbidden" means a wrong build or a wrong mechanism record.

| Case | Forbidden (normal / stress) | Main outcome |
|---|---|---|
| satP0 interior reproduction (T 33.2-35.4) | 0.0 / 0.015 (was V4 37%, V1 4.5%) | V2b 92% / 79% |
| sat just below P0 (31.5-33.5) | 0.0 / 0.01 (was V4 16-35%) | V2 or V2b |
| near P0 above (36-38.5); V1 counted only when drawn T < 37.5 | 0.01 / 0.02 (was 41%/65% V1) | – |
| L_min slow settle (ramp 15-30) | 0.015 / 0.015 (was V4 27%) | V1 31-37%, V5 57-63% |
| satP0 + production-step drawdown (t531-like) | 0.0 / 0.01 | V1x 40%, V5 35-47% |
| sat + drawdown | 0.0 | V5 45-55% |
| pnull + drawdown | 0.0 | – |
| E102-like | 0.0 | – |
| H_sat + interior 4-step spikes | ≤ 0.01 | – |
| H_satP0 + 4-step spikes | 0.01 / 0.055 | V1x 66-72% |
| L_min + 4-step spikes | ≤ 0.005 | – |
| **L_min + inflow ×1.15** | **0.15 / 0.185 V1** | – |

The last row is a known residual: P = 41 ± 1.7 overlaps the pre-registered tolerance P0 + 5. It was not tuned away, because tightening BAL_TOL would cut H_min's own p5 P_hat of 32. The G1 refit of P0 on W2 rows limits the damage.

**Discounted P(resolve) ≈ 0.65.** Weighting (judgment): about 30% chance the truth carries a production-step drawdown or slow-settle transient, where the resolve rate is about 0.5 (V5 otherwise). That gives 0.7 × 0.91 + 0.3 × 0.5 ≈ 0.79, then × 0.85 for general misspecification of my own simulator, giving about 0.65-0.67. The reviewer's figure is 0.55.

## (9) Sunday feasibility

**Tonight, at zero credits (about 2-3 h):**
- layer code for the single V1 form, with the domain gate D2 and both lead variants;
- unit tests;
- a PREREG draft;
- gate, stress and audit scripts, not run.

**Sunday:**

| Time | Step |
|---|---|
| ~08:00 | W2 runs |
| ~08:30 | Evaluator runs |
| ~09:00 | PREREG sealed on V1 |
| 09:00-14:00 | Fits, §7 gate, stress, late-horizon audit, parity |
| 14:00-15:30 | Verifier, then manual Production port |
| 16:00-19:00 | A/B |

**Risks:**
- two observables change in one layer;
- the gate is blind to the pinned regime;
- there is no slack.

P(built and gated by 20:00 | V1) ≈ 0.4 (judgment). **P(exploit | resolved) ≈ P(V1 | resolved) 0.22 × 0.4 ≈ 0.09.**

Every non-V1 verdict answers the user's question with no Sunday build work.

## (10) Credits remaining afterwards

**0.** Credits are non-transferable, and there is no later wave before the freeze. Each block has its own sealed question:
- A: reload/replicate;
- B: production law and balance;
- C: lead cap and P-cap.

## Interaction with the end-of-W1 state

W1 ended at r after a finished drain: drain_len 59, shipments 0.10, retail 0.003, supplier 362.8 at the cap. Nothing carries over. That is the same state class as before the recorded t998 onset (shipments 0.17, retail 0, supplier 364), so block A replays that onset. The twin predicts:
- withdrawal to about 301.6 at k1;
- a wave of about 42 at k6-13;
- T about 24.2 from k15;
- a drawdown of about −7.4/step to a bottom of about 24 at k36;
- then +12/step.

The one difference is that the rest before the current state was 75 steps at production 1.0 and maintenance 1.0, against 31 steps at production 0.22 before t998. V0 guards that. The k1 probe separates this state from a silent reset (shipments 20-35, supplier 80-120).

## Reconciliation with the sealed W1 wave-2 order

W1 rule 9 (D3.H_notrecv; P5 wave-2 rank 2) orders one-factor production 0.87 → 1.5 and lead 0.08 → 1.0 steps on a loaded baseline. Rule 4 excludes the maintenance-vs-idle pause.

This design runs exactly those two steps at the sealed levels. It adds:
1. the reload;
2. balance metrics;
3. an order: production first (at lead 0.08, unlike E102), then lead.

Maintenance is not stepped. PR10 applies, so the main session reviews and seals.

## Alternative (not in design.json)

Block B at production 1.25, the interior's value. L_min predicts T 34.3 and +1.4/step, a direct reproduction of the slow recovery. Now that V2b exists, production 1.5 also reproduces slow recovery under H_satP0, and it additionally tests the pinned regime. **Primary stays at 1.5.**

## Review response

The reviewer's verdict was "fix". Every blocking issue is applied; I disagree with none.

**B1: B_INFLOW did not check the balance, and there was no slow-at-P0 class.**
- (a) B_INFLOW now requires P_hat_B ≥ 40.71.
- (b) B_BALSLOW maps to the new sealed verdict **V2b** (text as requested).
- (c) The slope_B window is now k54-75 with at least 6 rows. I also added a settle check (ramp_B ≤ 1.5, else B_UNSETTLED → V5), because the window change alone still sent 50% of slow-settle L_min draws to V2b (a wrong "no pinned regime" record). With the check, slow settle gives V1 or V5 and forbidden outcomes fall to 1.5-2.5%.
- (d) H_satP0, H_pin_weak (near-P0-above) and H_min_slow were added. The confusion matrices are in selftest.json. The evaluator, design and forecast shas were re-sealed.

**B2: V1 fired on a falsified magnitude.**
- V1 now requires the unpinned B throughput to be ≥ 37.5, otherwise the new verdict **V1x** (no build).
- I used the **median** of shipments on the slope rows, not the mean. With the mean, one-off releases pushed H_pin_weak to V1 in 10% of normal and 29% of stress draws, and interior-style 4-step spikes sent H_satP0 to V1 in 46-65%. With the median these are 1% and 1-5.5%. Under true L_min the median is 41.35 [39.68, 45.3], so V1 power is unchanged (0.92).
- The balance P_hat still uses the mean, because spikes deplete the supplier.

**B3: counter-evidence.** All four items are recomputed in x08 and added above. The L_min fit is restated as "8 chosen points; t531 and E102 contradict it". The interior T is restated as a mean with spikes. P(V1) is lowered to about 0.2, with the upside and P(exploit) recomputed. One correction to the review: the interior spikes come every **4** steps (24% of rows), not every 12.

**B4: domain.** D2 now requires maintenance ≤ 0.5 and lead ≤ 0.6 unless C_PCAP or C_DECL cleared lead 1.0. Under C_LEADCAP it is lead ≤ 0.6 with no lead term, so a single form is deployed. The layer is sealed byte-identical to st2 outside D2, and the exposure was recomputed for D2 (x09).

**Minor issues:**
- C-class accuracy is now part of P(correct).
- A sent row is required for every ok row.
- The stale x07 json was renamed.
- The fast-regime term is flagged, with totals shown without it.
- P(gated | V1) was lowered to 0.4.
- Bottom timing is recorded as out of scope.

## Disclosures

**Outside shadow/run.sh:**
- v1: a read-only pretty-print of RESULT_W1.json, and string edits of my own w2sim.py and selftest_w2.py.
- v2:
  - one python3 heredoc that string-edited my own evaluate_w2.py (the first review fix);
  - one read-only `python3 -c` pretty-print of my own design.json;
  - one no-op `python3 -c "print()"`.

  All later v2 edits ran as scripts through shadow/run.sh.

**Never opened or used:**
- No Production path, credential file, ledger, leaderboard, recalibration file or public receipt.
- No git.
- Incumbent public scores were not used for any choice.
