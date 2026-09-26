# W1-ad_auction: Wave-1 extension design for ad_auction (sealed Fri 2026-09-25)

This design continues the E103L long run (`-6j6lXrAQeVHJgFdyTpJSz2KnIqepoOb`, 1,150 ok rows, t = 1..1150) at t = 1151. It uses **160 credits** against a cap of 175. The last 15 are not spent, because no question here needs them.

| item | value |
|---|---|
| actions_sha256 | `b1dc8e76b867316c33bb8e3f3b05bd454c56ef91e8ac6ee37f6a875342952236` |
| forecast.json sha256 | `d22b9a78892a72c8186b7066eba1e344be7a163554182b6c4ed49e4ee61830c8` (a rerun of forecast.py is byte-identical) |
| fallback actions_sha256 | `3779198fa49220b30a18db02d4b76f5bdb1a5abff21b43ffa710736bf5b0ece8` (90 credits) |
| promoted chain | st3 = st1 (L1 l1v0 + auction_capkill) + ad_auction_reach, `e703c3a6…c274`, public 0.7685 |
| previous public-verified | st1, `e37e7395…f976`, public 0.7426 |

## 1. Question

The run continues from its t = 1150 state, which is a 24-step hold at a binding cap (bid 4.69, cap 20, breadth 0.738) that followed a 31-step pulse. The question has four parts:

- **(a) Late-run r level.** Is the promoted st3 chain right at the reference recovery action r after 90 steps of relaxation? st3 predicts spend 11.18. The real replicates at the same lag read 12.45.
- **(b) Low bid with broad targeting.** Is st3 right at bid 0.5 / cap 100 and at bid 1.0 / cap 20, both at breadth 1.0? Neither point has ever been observed. L1's win collapses to about 0.03 there, and st3 and st1 disagree on spend by 16 to 28.
- **(c) r re-entry.** Is st3 right when r resumes after that broad exposure? st3 predicts spend pinned near the cap (19.9); st1 predicts 6.4.
- **(d) Conversions.** Does the chain's unmodelled conversions output hold up in all of these places?

These are the audit priorities for ad_auction: low bid × broad targeting, the r level, and conversions. They are refined with the recorded evidence:

- The r4 scout's recorded reserve experiment and the r4 verifier's largest-disagreement list (`structure/r4/judge_input/ad_auction_scout.json`).
- Memo §2, §8 and §9 (`lanes/sys_ad_auction/SYSTEM_RESEARCH_MEMO.md`).
- Tonight's st3 diagnostics (`structure/r6/checks/st3_diag/x01,x03,x05`).

## 2. Schedule and why each hold is this long

k = t − 1150.

| block | action (bid, cap, breadth) | k | t | credits | length set by |
|---|---|---|---|---|---|
| A | r (1.5, 20, 0.55) | 1-90 | 1151-1240 | 90 | See note A below. |
| C | (0.5, 100, 1.0) | 91-115 | 1241-1265 | 25 | See note C below. |
| B | (1.0, 20, 1.0) | 116-140 | 1266-1290 | 25 | Same as C. The cap of 20 is the r cap. This is the point the r4 verifier called a "likely layer loss" (st3 4.5 against a plausible 10-20). |
| D | r | 141-160 | 1291-1310 | 20 | See note D below. |

**Block A.** k = 1 is the probe. After a pulse, real r spend recovers with an e-fold of about 22 steps (memo §1.4; `a04_out.txt`: 7.43 → 12.65 by +99). k = 61..90 is therefore more than 3 e-folds in. It is also the only lag window where two real replicates exist:

| replicate | window | spend | slope (per step) | conversions | win |
|---|---|---|---|---|---|
| P1 | t = 221..250 | 12.46 | +0.010 | 2.93 | 0.262 |
| E103L | t = 601..630 | 12.44 | +0.011 | 2.94 | 0.263 |

The 300-step interior hold was flat for 240 steps after its first 60 (`x01_segments.txt`). No real data therefore needs a longer hold to reach the level.

**Block C.** At constant action the win map is static within a few steps (memo §1.3). k = 91..95 is therefore the onset, and k = 96..115 gives 20 read steps. That covers the spend decay while fresh outer bins are depleted, and about 70% of the conversion-queue fill (τ ≈ 20, memo §1.5). E103L never used a breadth above 0.775, so the bins above 0.775 are fresh.

**Block D.** Rested re-entry at r pins spend to the cap. st3 predicts 4 pinned steps, with a decay to 15 by k = 160. A fresh audience pins for 30 steps (P1 and E103L, t = 1..30). Twenty steps shows whether the pin lasts a few steps (reach τ 69.6), much longer (faster recovery without exposure), or not at all (depletion by nesting).

**Order.** A comes first:

- r is the natural probe, and a reset reading at r is known exactly.
- A reproduces the known post-pulse relaxation 1,000 steps later, which is the cleanest late-horizon comparison.
- A puts the inner audience at its r equilibrium before the broad blocks.

C (low exposure) comes before B, so B sees a nearly undisturbed state. D follows B, the block with the most broad exposure, so it reads the nested-depletion effect of that exposure.

## 3. Hypotheses and predicted signatures

All numbers below are in `design.json` → `hypotheses`. Model values are the sealed open-loop rows in `forecast.json`. "Reach replay" is the promoted reach layer driven by a given or observed win (its own fit mode, `evaluate.reach_cond`).

| id | predicted signature |
|---|---|
| H_A1 history-free r | Spend over k = 61..90 is 12.45, band [11.9, 12.8]. Slope is +0.011, band [−0.01, 0.03]. Conversions are 2.94, band [2.65, 3.15]. Win is in [0.25, 0.275]. Mean spend over k = 1..5 is ≤ 11.5, so the approach is from below. |
| H_A2 st3 r level | Spend over k = 61..90 is 11.18 (st3), band [10.9, 11.6]. The reach replay with the real r win of 0.262 gives 11.27. |
| H_A3 high or rising r | L_A ≥ 13.0 (l2v0: 13.44), or L_A > 12.8 with slope > 0.03. st1/l1v0/pace read 12.01 there but are rising at 0.118 per step toward their r level of 15.6. |
| H_C1 reach spend low at bid 0.5 | S_C (k = 96..115) is 3.38 for st3, band ≤ 8. The reach law with win 0.035-0.08 gives 2.8-5.9. |
| H_C2 additive spend | S_C is 31.5 for st1/l1v0/pace and 50.1 for l2v0, band ≥ 15. |
| H_B1 L1 win collapse is real | W_B (k = 121..140) is 0.028 and S_B is 4.05 for st3, with bands ≤ 0.05 and ≤ 7. |
| H_B2 real win floor | W_B is 0.109-0.137. This is E102S's bid-1 win (0.144 fresh, 0.180 depleted) times the breadth-1.0 factor 0.76 (E102S at bid 3). Every real step with bid ≥ 0.99 and cap ≥ 10 has win ≥ 0.116 (adv MEMO §3). The reach law with win 0.09/0.12/0.16 gives S_B of 11.9/14.7/18.0, so the band is [10, 20] with e_cond_B ≤ 3. |
| H_B3 cap-pinned spend with collapsed win | st1 and pace predict spend 20.0 with win 0.028/0.020. That spend is not consistent with win × price × reach: e_cond_B is about 16-17. |
| H_D1 rested re-entry | S_D5 (k = 141..145) is 19.9 for st3. The reach law gives 20.0/18.1/16.8/15.3 as the C/B win rises. The band is e_cond_D ≤ 2. |
| H_D2 depleted re-entry | S_D5 ≤ 12. st1/l1v0/pace predict 6.4 and l2v0 10.1. Real first post-pulse r steps read 7.8-8.6. |
| H_D3 fast recovery without exposure | bias_D = mean(observed − replay) over k = 141..160 is ≥ +3. A fresh audience pins for 30 steps. |
| H_CONV chain conversions hold | CS_conv ≥ 0.87, which is the deployed in-sample E103L conversions score of 0.874. The failure band is < 0.80; the S1 holdout score was 0.760. |

## 4. Decision rules (pre-registered; computed only by `evaluate.py`)

| rule | metric | threshold | consequence |
|---|---|---|---|
| DR0_probe | conversions at k = 1 | ≥ 1.5 | Continue. Otherwise stop after at most 1 credit and run the fallback. A reset empties the queue: every reset's first reading is 0.000-0.002. Continuation forecasts read 4.0-5.4, and the real queue was 3.29 at t = 1150. Spend at k = 1 is a cross-check only (a reset reads 19.98-20.15). |
| DR0_completeness | ok rows per window | < 80% of a window missing voids that rule; > 16 rows missing voids all rules | Void means inconclusive; wave 2 re-asks. |
| DR_A1 | L_A, b_A over k = 61..90; S_A0 over k = 1..5 | (i) [11.9, 12.8] with slope in [−0.01, 0.03]; (ii) ≤ 11.6; (iii) ≥ 13.0, or > 12.8 with slope > 0.03, and S_A0 ≤ 11.5 | (i) **Build the ad_auction_reach r-level fix in Round 6** (recorded risk 1: kappa·tau varies with breadth). Its holdout is k = 1..90 and it passes if the mean error over k = 61..90 is ≤ 0.4. (ii) Keep; no refit. (iii) Flag reach for triage; wave 2 becomes a ≥ 150-step r continuation. |
| DR_A2 | C_A (conversions, k = 61..90) | [2.65, 3.15] | Inside: the conversion layer can be time-invariant with an r target of about 2.94. Outside: it needs a slow state, and wave 2 reads r again. |
| DR_C1 | S_C | ≤ 8 / ≥ 15 | ≤ 8: st3 is confirmed where st1 is off by 1σ; keep. ≥ 15: flag reach for triage (its price law is untested below bid 1). |
| DR_C2 | W_C | ≥ 0.08 | The win-map build must also correct the win at bid ≤ 0.5. |
| DR_B1 | S_B and e_cond_B (spend minus the observed-win reach replay) | S_B ≥ 10 with e_cond_B ≤ 3 / S_B ≥ 10 with e_cond_B > 3 / S_B ≤ 7 / otherwise | **Build auction_winmap in Round 6** (details below). / Flag reach for triage and design a wave-2 low-bid ladder. / Keep the incumbent. / Inconclusive: wave-2 ladder at bid 0.75/1.25. |
| DR_B2 | W_B | ≥ 0.08 / ≤ 0.05 | Build auction_winmap for the win observable (chain 0.028). / The collapse is confirmed; no low-bid win build. |
| DR_D1 | S_D5, bias_D, e_cond_D (k = 141..160) | In order: S_D5 ≤ 12; bias ≥ +3; bias ≤ −3; e_cond ≤ 2 | Flag reach nesting for triage. / The Round-6 reach fix also refits recovery without exposure (holdout D). / Flag nesting. / Confirmed; keep. |
| DR_CONV | CS_conv over k = 1..160 | < 0.80 / ≥ 0.87 | **Prioritise the conversion-queue layer build in Round 6** (memo §9.2), with the extension as its holdout. / No conversions build. |

**auction_winmap (the DR_B1 build).** Win becomes a monotone bid CDF × a breadth factor × the pacing throttle, as in memo §9.1 and the candidate_pace throttle. It runs before reach, so the reach layer is driven by it. Its anchors are W_B, W_C and the E102S bid map.

**Why the observed-win replay is a fair cause test.** Real pacing is proportional, so the replay stays fair when the cap binds. On the real cap-pinned steps of all five runs its MAE is 0.21-1.07 (`work/w09_pin_check.py`).

**Checks.** `work/w10_pipeline_test.py` runs the whole evaluator on synthetic logs, for both the extension and the fallback. `evaluate.py --selftest` reports every rule's verdict when each forecast is taken as the truth (`work/selftest.json`).

## 5. Holdout value and triage

No model has seen t > 1150. The 160 rows are therefore a genuine late-horizon holdout for every promoted and alternative model:

- st3, st1 and l1v0 were fitted on all 1,730 real rows.
- l2v0 was fitted on P1 only.
- candidate_pace is the l1v0 root plus a pacing stage.

The extension is the only data beyond t = 1150 that can ever exist.

**Pre-registered triage.** The metric is computed on spend, the reach layer's only observable. win_rate and conversions are byte-identical in st3 and st1.

- S(m) = mean over k = 1..160 of 1/(1 + |e|/σ_spend), with σ_spend = 19.1134 (from `boot.sd_for`).
- δ = S(st3) − S(st1).
- If δ < −0.02, flag ad_auction_reach for triage in Round 6.

The predicted δ depends on what the truth turns out to be:

| truth | δ | flags? |
|---|---|---|
| st3 | +0.278 | no |
| st1 | −0.278 | yes |
| l2v0 | −0.032 | yes |
| real A + chain-like C/B | +0.243 | no |
| real A + win-floor C/B | +0.126 | no |

The composite truths use the real P1 relaxation for block A and the reach law for C/B/D; they are illustrative only. The triage flags only if the truth resembles the additive or corridor spend models.

**Secondary scores.** Every model's score on all observables and per block is reported but does not trigger anything. That includes capkill (st1 against l1v0, which differ only in B).

## 6. Probe and fallback

The first action is r, and its reading decides continuation (DR0).

If the gateway refuses t = 1151, or the reading is a reset reading, stop after at most 1 credit and run `fallback_fresh_reset`. It uses one fresh reset with **no reroll**. The initial reading carries no information for ad_auction (memo §1.1), and all five models are y0-invariant: the rows are identical for two different initials. It then runs these blocks:

| block | action | k |
|---|---|---|
| FC | (0.5, 100, 1.0) | 1-25 |
| FB | (1.0, 20, 1.0) | 26-50 |
| FD | r | 51-90 |

That is 90 credits, so probe plus fallback is at most 91.

FD is 40 steps so it can see the end of a pin that could last as long as a fresh reset's 30 steps. The fallback asks the low-bid × broad and re-entry questions from the state test episodes actually start in. The late-run r-level question (A) cannot be asked from a reset and is not asked.

The fallback forecast is computed **before the first fallback step** with `forecast.py --fallback-initial '<reset initial JSON>'`, which writes `forecast_fallback.json`. It uses the same five folders with the same folder hashes. Its rows must reproduce the y0-invariant rows sha256 `d00238e8…ebbe4` recorded in `design.json`. Evaluate it with `evaluate.py --fallback-observed <fresh-run.jsonl>`.

## 7. Deliberately not asked

- **A clean A3 (broad-introduction priming) test.** It needs both orders from matched states with a 30-step bid-0 queue drain between broad and narrow phases, about 140 steps (memo §8.2). Block D's conversions could suggest priming, but the queue backlog confounds them (memo §3), so D carries no A3 decision. This is a wave-2 candidate.
- **The p equilibrium and long p holds.** p is a pulse action in the tests, and st3 and st1 already agree there (30.9 against 31.8 at t = 3999).
- **The interior λ-mix level.** It has already been measured flat for 240 steps (21.9).
- **Narrow breadth (0.1) holds.** The reach layer's narrow level, and the bid × budget surface.
- **The bid-0 and cap-0 corners.** The identities I1 and I2 already hold on 188 real steps.
- **A ≥ 150-step r continuation.** It is only triggered by DR_A1(iii) in wave 2.

## 8. Files and reproduction

All commands run from `<shadow-lab>`, only through `bash shadow/run.sh`.

| file | purpose | command |
|---|---|---|
| `forecast.py` | Seals `forecast.json`; verifies the ledger folder hashes of st3, st1, l1v0, l2v0 and candidate_pace. | `bash shadow/run.sh reserve/wave1/ad_auction/forecast.py` |
| `evaluate.py` | The only implementation of the rule metrics and triage. | `bash shadow/run.sh reserve/wave1/ad_auction/evaluate.py --observed <continued-run.jsonl>` |
| `make_design.py` | Writes `design.json`. Every predicted number is computed here from forecast.json, evaluate.py and `data/runs`. | `bash shadow/run.sh reserve/wave1/ad_auction/make_design.py` |
| `work/` | Exploration and evidence scripts: w01 model forecasts of candidate schedules, w02/w04/w08 real replicates, w03 real support, w06 reach law under hypothesised wins, w09 replay under pacing, w10 pipeline test. | |
