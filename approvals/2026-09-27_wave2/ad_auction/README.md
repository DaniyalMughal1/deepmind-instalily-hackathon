# W2-ad_auction: Wave-2 design for ad_auction (planning only, 0 credits spent)

**Recommendation: RUN, 60 credits (of 110).** The design is one late-horizon hold with the budget binding: bid 4.0, budget_cap 30, breadth 0.775, for 60 steps. It extends the guarded E103L run from t = 1311 to 1370.

It answers the user's question "reach recovery level / win-rate interaction" in the one place where that interaction matters for the leaderboard. When the budget binds, the win rate follows the reach state: win = cap / (p(bid) · Opp_t). That identity is a zero-parameter Round-7 candidate.

The coupled drift itself is not new. Real short binding holds already show it in both directions: E103L 1127-1150 has an observed slope of −0.0028/step against −0.0029 for the identity (falling, audience recovering); 817-831 has +0.0020 against +0.0014; 1089-1095 has +0.0048 against +0.0043. What W2 adds is a **60-step hold in the depletion direction at breadth 0.775** (the longest prior binding hold at breadth ≥ 0.75 is 24 steps) and an **out-of-sample level check**.

This README was re-sealed after adversarial review r1. See "Review response" at the end.

| item | value |
|---|---|
| design.json sha256 | `d0a7a27709643f3f8baba8f365c7ef96aa9690068c25838d37fe72f95f109315` (re-sealed after review r1) |
| actions_sha256 | `7e655560acd407cf706a97768f0a191e112c262b3f91a1ad1a9b60502b061db4` (60 × {bid 4.0, budget_cap 30.0, targeting_breadth 0.775}) |
| forecast.json sha256 | `54e4af3e2e5a9a175b6a7cc5e6bc39210a9adc070ec0abcf74a7d27e59dc1ae5` (a rerun is byte-identical) |
| evaluate_w2.py sha256 | `988f82ca5918581f8d8164d660ae7d102e556a48771b4d1dad266c80fcbdba2f` |
| w2common.py sha256 | `de761203bb4f5958f93c8cec47b5aa694f741fb73c5f8d83abe3d81b01661048` |
| selftest output | `selftest/selftest_w2.json` (sha256 `e68810c8…4921`) |
| incumbent | st3 (L1 l1v0 root + auction_capkill + ad_auction_reach), folder `e703c3a6…c274`, verified in forecast.py |

## 0. What the zero-credit evidence already settles

These findings shape the design. Scripts are in `work/`, and every number comes from them.

1. **The reach r level is already pinned. No credits are needed for it.** At r, the offset (observed spend minus the reach law driven by the observed win) behaves the same way after every block type:
   - it grows from about 0 at re-entry to **+1.2..+1.37 by n_r ≥ 21** (n_r = steps since entering r);
   - this holds after 5 post-pulse or post-block segments (P1 161-280; E103L 421-480, 541-640, 684-728) and W1 A: +1.17 at n_r 61-90, on late-horizon data no model had seen (`w10_offset_nr`);
   - the settled level is 12.40-12.62 in every replicate.
2. **The r-level fix is not a pure refit.** I tried five reach forms, each fitted on data/runs with the observed-win driver:
   - refit of the 5 parameters, with or without W1 rows;
   - a non-depletable floor;
   - breadth-dependent kappa;
   - convex depletion;
   - two pools;
   - relative weighting.

   All of them leave the W1 r level 1.0-1.4 low, except relative weighting. That one reaches -0.63 but makes the pulse levels worse, from +5.3 to +8.1 (`w02`, `w03`, `w04`). A Round-7 reach fix would therefore have to be an r-local correction built from the existing replicates. W2 cannot help it much (item A1 below).
3. **Round 6's diagnosis of the D window needs a correction.**
   - The win-map failed PR14 on D (k = 141..160) mainly because of the **post-broad r win**. The chain predicts 0.250 against 0.283 observed; the win-map build left the chain win untouched at r. Its spend of 14.81 against 16.32 observed follows that win.
   - With the observed win, the frozen reach law is only 0.22 off in D (W1 `bias_D`). So the D failure is win-driven, not caused by the reach r level.
   - After broad low-bid exposure, the r win stayed elevated for 20 steps (0.281 → 0.284). After pulses it decays within about 10-20 steps (0.28-0.29 → 0.262).
   - The synthetic banks put **0.02-0.16% of steps** in the post-broad-low-bid r regime (`w11`). That is not worth credits.
4. **At a non-binding r, the win does not depend on the reach state.** In W1 A the win was flat (0.263, slope 0.0) while reach spend recovered from 9.4 to 12.5. In W1 D the win was flat at about 0.28 while reach spend decayed from 18.7 to 13.9.
5. **Where the budget binds, the win rate is set by the reach state, and st3 ignores this.** On 151 binding rows of data/runs + W1, the identity cap / (p · Opp_t), with the frozen best-public reach law driven by the observed win, has MAE **0.013**. The st3 chain has MAE **0.077** (`w07`). The 0.013 is **in-sample** for the reach law, which was fitted on these runs.
   - Examples: E102S (5, 10, 0.55): observed 0.194, identity 0.182, chain 0.427. E103L 1127-1150 (4.69, 20, 0.738): observed 0.292, identity 0.272, chain 0.421.
   - The 30-step reset pins at r rise from 0.14 to 0.23 exactly as the identity predicts, with MAE 0.005-0.009.
   - Open loop, as a layer on st3 (`w08`): it fires on 163 real steps and worsens 7. The win-score gain per fired step is +0.12 to +0.41; whole-run win scores rise by +0.012 to +0.037 on every run.
   - The synthetic banks fire it on **8.4-14.6% of steps**, where it moves the win by 0.14-0.20 on average (`w11`).
   - What is untested: data/runs has no binding hold at breadth ≥ 0.75 longer than 24 steps. That is exactly the power_grid_tcl failure mode, where long holds that no data covered lost publicly.

## 1. PRIMARY experiment: W2-T, a long binding hold (in design.json)

**(1) Exact credits.** 60, in extension mode. The cap is 61, allowing a probe plus the fallback. Worst case (refused, so probe plus fresh-reset fallback) is 61.

**(2) Exact schedule.** One block. The full list is `design.json → actions` (60 identical dicts).

| block | k | t | action (bid, budget_cap, breadth) | steps |
|---|---|---|---|---|
| T | 1-60 | 1311-1370 | (4.0, 30.0, 0.775) | 60 |

Why this action:
- It binds robustly. The identity win is 0.21 → 0.32, while the unthrottled near-p win is about 0.49 (E103L bid 4.2-4.7, non-binding; judgment) and the st3 chain is 0.37-0.43.
- It is new: data/runs has no binding at breadth ≥ 0.75 beyond 24 steps.
- The breadth is the reference-pulse breadth, and the budget is low. The throttle fires in every bank category except recovery.
- The identity drift is large, +0.074 from k 6..15 to k 41..60. That is well above noise (win σ 0.0051) and above the slow drift seen at a constant non-binding action (+0.026..+0.064 over whole pulses).

The action was chosen from a scan of 150 candidate actions (`work/w09`, `w12`). Of the actions that bind robustly, it has the largest identity drift. Its minimum margin (st3 chain win / sealed identity win) is 1.22 at k = 80, and the hold stops at k = 60.

**Probe (DR0).** The probe reads the conversions at the first ok row with k ≤ 3; a reading ≥ 1.5 means the run continues. The purchase queue at t = 1310 is 4.58 and drains with τ about 8. Every data/runs reset reads 0.0 / 0.0 / 0.16-0.17 at k = 1 / 2 / 3, so a lost k = 1 row no longer voids the run.

**Runbook and fallback** (also in `design.json → runbook`):
1. Run `gw.py extend design.json`.
2. If the k = 1 call errors (HTTP or network, no ok row), retry the same step up to 3 times. **Do not release the guard on an errored call.**
3. If the gateway explicitly refuses start_t = 1311, or the probe fails **with ≤ 1 credit consumed**, release the guard and run the same 60 actions from one fresh reset, with no reroll. st3 and the throttle are y0-invariant, which forecast.py asserts. The fresh-reset rows are already sealed in `forecast.json → fallback_fresh_reset`. The worst case is 61 credits.
4. If the probe fails **after more than 1 credit was consumed**, there is **no fallback**: 60 more credits would exceed both the remaining budget and the cap of 61. The result is INVALID, and Round 7 follows the PR07 order. The evaluator reports `fallback_allowed` either way.

**(3) Unresolved mechanism.** It is the win rate × reach state interaction under a binding budget, in a long late-horizon hold at broad targeting. The candidate says the throttled win moves with the audience state: as the p-breadth pools deplete at pinned spend, Opp falls, so the win rises. Nothing beyond 24 steps at breadth ≥ 0.75 tests this. It decides whether the Round-7 candidate `auction_throttle` is safe in the public "sustained" episodes (7-10% of bank steps fire there).

**(4) Competing hypotheses.**

| id | statement |
|---|---|
| H1_coupled | The identity holds all through the hold. The win follows cap/(p·Opp_t), with the reach state carried by the observed win to t = 1310, and rises. |
| H2_static | The budget binds, but the throttled win is a flat level with no reach coupling. |
| H3_no_throttle | The budget binds, but the win stays at the unthrottled chain level. The identity fails at broad breadth. |
| H4_unbound | The demand drops below the cap because the law overstates Opp. The throttle regime is not held, and the win returns to about 0.49. |
| H5_falling | The budget binds and the win is below the chain, but it falls. The coupling has the wrong sign because the law's state is wrong. |
| (H1_strong) | Coupled drift, but depletion is faster than the law (drift scale above about 2, or a positive level offset). The win starts throttled (W_early < 0.33) and rises past 0.33. The mechanism is H1, but the sealed candidate under-predicts the late win, so this is **not a build label**. Added in review r1. |
| (H12_ambiguous) | 0.010 ≤ D < 0.035. The sign is right, but the drift cannot be separated from a static level plus a slow rival drift. This outcome is labelled unresolved. |

**(5) Sealed predictions.** The values are noise-free and computed by `evaluate_w2.metrics`; they are also in `forecast.json → hypotheses`.

Windows: pin k = 6..60, early k = 6..15, late k = 41..60, mid k = 6..60. G is the candidate's win score minus st3's, with σ 0.16591.

| id | M_pin | W_early | W_late | D | W_mid | G_all | G_late | label band |
|---|---|---|---|---|---|---|---|---|
| H1 | 30.0 | 0.226 | 0.300 | +0.074 | 0.267 | +0.311 | +0.260 | pinned, W_mid < 0.33, D ≥ 0.035, W_late − identity in [−0.03, +0.06] |
| H2 | 30.0 | 0.226 | 0.226 | 0.000 | 0.226 | +0.406 | +0.366 | pinned, \|D\| < 0.010 |
| H3 | 30.0 | 0.411 | 0.429 | +0.018 | 0.426 | −0.539 | −0.498 | pinned, W_mid ≥ 0.33 **and** W_early ≥ 0.33 |
| H4 | 24 (judgment) | 0.49 | 0.49 | 0 | 0.49 | −0.324 | −0.307 | not pinned (M_pin < 29.0 or pin fraction < 0.9) |
| H5 | 30.0 | 0.226 | 0.152 | −0.074 | 0.184 | +0.333 | +0.226 | pinned, D ≤ −0.010 |

Sealed open-loop rows for k 1-5 / 6-15 / 21-30 / 41-60:

| series | k 1-5 | k 6-15 | k 21-30 | k 41-60 |
|---|---|---|---|---|
| st3 win | 0.385 | 0.411 | 0.430 | 0.429 |
| candidate (st3 + throttle) win | 0.178 | 0.191 | 0.218 | 0.264 |
| fit-mode identity | 0.212 | 0.226 | 0.254 | 0.300 |

The st3 spend is 30.0 on all 60 steps, the same as the candidate's. The candidate sits 0.035 below the fit-mode identity because st3's open-loop reach state is less depleted. That in turn comes from its collapsed W1-B win of 0.028 against 0.128 observed. This error is inherited, and G measures it fairly.

**Decision rules** (mechanical, in `evaluate_w2.py`):
- **DR0_probe:** see the runbook above.
- **DR0_completeness:** more than 6 missing rows, or any window with less than 80% ok rows, gives INVALID.
- **DR_LABEL**, applied in order:
  1. not pinned → H4_unbound;
  2. W_mid ≥ 0.33 and W_early ≥ 0.33 → H3_no_throttle;
  3. D ≤ −0.010 → H5_falling;
  4. |D| < 0.010 → H2_static;
  5. D < 0.035 → H12_ambiguous;
  6. W_mid ≥ 0.33 → H1_strong;
  7. level_diff_late in [−0.03, +0.06] → H1_coupled, otherwise H1_level_off.
- **DR_BUILD:** pinned, **and** the label is one of {H1_coupled, H1_level_off, H12_ambiguous, H2_static}, **and** G_all ≥ +0.05, **and** G_late ≥ +0.03. If it fires, **BUILD auction_throttle** as the one ad_auction Round-7 candidate, with the 300-step binding-hold stress required for **every** build label. Otherwise the verdict is NO_THROTTLE. H1_strong never builds.

**(6) Candidate built under each outcome.**
- **H1_coupled, and H1_level_off / H12_ambiguous if DR_BUILD passes:** `auction_throttle` on st3, after `ad_auction_reach`.
  - Output: win_rate = cap / (p(bid) · Opp_t) on steps where the reach demand chain_win · p · Opp_t ≥ cap. Everywhere else it is the chain win.
  - Spend, conversions and the reach state are unchanged, because on binding steps weff = cap/(p·Opp) whatever the win.
  - **0 fitted parameters.** The reach constants stay frozen at best-public.
  - The regime it replaces is the win on every budget-binding step (163 real steps; 8-15% of bank steps).
  - The section-7 gate is not vacuous (S1/S2/S3 see the 163 binding steps). W1 and W2 rows are late-horizon checks only.
- **H2_static:** the same layer.
- **Every build label** needs a 300-step binding-hold stress before any upload. The long-hold risk is the reason this experiment exists.
- **History.** This is not a retuned retry:
  - Round 1's proportional pacing throttle (`structure/ad_auction/candidate_pace`) was gated but never uploaded; it worsened 34 of 91 fired E103L steps.
  - Round 6's win-map used max(chain, min(m, cap/(p·Opp))), which can only **raise** the win.
  - auction_throttle **lowers** the win to cap/(p·Opp_t), using the reach-law Opp on binding steps. That is a different mechanism.
- **H1_strong, H3, H4, H5, or DR_BUILD fails:** no throttle build. The Round-7 ad_auction candidate falls back to the order of the sealed W1 precedence PR07. First comes the reach r-level fix, as an r-rest-local level and win correction (§0.1 evidence, W1 A holdout |mean err k61..90| ≤ 0.4). Then comes the conversion-queue layer. Both need zero credits. If neither is gated by the freeze, there is no candidate.

**(7) Expected public upside of auction_throttle** (DR_BUILD firing):
- Exposure: the throttle fires on 8.4% / 8.7% / 14.6% of steps in the three synthetic banks. These banks use our own category guesses and have no ground truth.
- Per-fired-step gain on data/runs: +0.184 on the win observable, weighted over 163 steps, so +0.061 of the 3-observable mean at design σ.
- Product: +0.005 to +0.009 at design σ. The public-matched scale k = 0.2844 gives +0.011 to +0.019; that scale is from the W1 analysis and is used here for sizing only.
- Discounts: the Round-5 layer mean is +0.010, and the public/S1 ratio is 0.61-1.5. The candidate loses to st3 when the true drift is ≥ about 1.3× the law's with a positive level offset, and DR_BUILD then refuses (see the H1 grid below). The chain-win errors also leak into its Opp state.
- **Central +0.006, range −0.003 to +0.018, P(paired public gain ≥ +0.005) ≈ 0.5** (judgment), conditional on DR_BUILD firing. The central was lowered from +0.007 to the reviewer's figure.
- **P(DR_BUILD fires) ≈ 0.51** (`work/w13_pbuild.json`; the previous 0.75 was optimistic):
  - The prior is anchored on the three real high-bid holds: level offset U[0, +0.045] and drift scale U[0.9, 1.5], with W1 noise. Under it, P(build | H1) = 0.579.
  - With the offset restricted to the observed +0.019..+0.038, P(build | H1) = 0.437. At scale 1.0 with a realistic offset it is 1.00.
  - Family weights (judgment): H1 0.80, H2 0.05, H3/H4/H5 0.15. That gives 0.80 × 0.579 + 0.05 = 0.51, with a range of about 0.40-0.65.
- The unconditional expectation from the throttle path is about +0.006 × 0.51 × 0.8 ≈ +0.0025.

**(8) Probability of resolving the ambiguity.**
- Selftest (`selftest/selftest_w2.json`, re-run after review r1; 300 noisy draws per hypothesis, noise from W1: win σ 0.0051, spend σ 0.074, conversions σ 0.015):
  - **extension nominal:** P(label right) = 1.00 for every hypothesis, with a 5 × 5 diagonal confusion matrix.
  - **extension perturbed**, widened in r1: drift scale U[0.5, 2.5], level offset U[−0.02, +0.06], H2 slow drift ±0.005, H3 ±10%, H4 random unbound levels.
    - H1 → H1_coupled 146, H1_level_off 69, H1_strong 85. That is P(label right) = 1.00, with **0 labelled H3**.
    - H2 → H2_static 299, H12_ambiguous 1 (0.997). H3, H4 and H5 are each 1.00. The mean is 0.999.
  - **Build decision:** it matches the noise-free oracle in 0.993 (H1) to 1.00 of draws. Across the widened H1 range the evaluator builds in 0.393 of draws, and so does the oracle. That share is a stress range, not a prior; see (7) for the anchored P(DR_BUILD).
  - **H1 grid** (the reviewer's r01 grid, noise-free: offset −0.02..+0.06 × scale 0.5..2.5, 45 cells): **0 H3 mislabels**, where the previous rule gave 15 of 45 (`work/w14_old_rule_grid.json`). There are 17 build cells.
  - **Fresh-reset fallback:** 1.00 nominal. Perturbed, the mean is 0.989: H1 has 16/300 H12_ambiguous at scale ~0.5, because the fresh-reset identity drift is only +0.060. The build decision is still 1.00 right.
  - Empirical binding spend noise (reviewer resample, sd 0.174, 2.3% of rows below cap − 0.5) gives a pinned rate of 0.9975. This is not material.
- **Discounted to 0.82** (0.85 before review; the reviewer's figure is 0.80). The truth may lie outside all five families; for example, it could bind, rise, then unbind late in the hold. A non-stationary rival drift under binding could also mimic or mask the reach coupling, and the 0.035 H1/ambiguous boundary is judgment. Noise is not the limit (win σ 0.005 against effects of 0.07-0.2). The extra −0.03 covers truths near the new W_early = 0.33 boundary, such as a slow throttle onset from the chain level, which would read as H5.
- All INVALID paths return INVALID: truncated (20 missing rows), malformed line, wrong actions sha, reset reading at the probe, duplicate row, NaN observation, empty file.
- Two logs stay valid: one with 4 missing rows, and one with only the k = 1 row missing (the probe reads k = 2).
- A reset reading with a full log gives INVALID with fallback_allowed = false. A reset reading after a single step gives INVALID with fallback_allowed = true.

**(9) Sunday feasibility.** Realistic, if DR_BUILD fires by about 09:30.
- The layer is about 40 lines. `w2common.throttle` is already the apply-side form, and the fit is a no-op.
- The chain registration follows `structure/r6/sat/ad_auction/layer.py register()`.
- Estimated time: PREREG 0.5 h, gate (S1/S2/S3) 0.75 h, stress plus harness plus 300-step binding-hold stress 1 h, verifier 1 h, Production port 0.5 h. That is about 4 h, so it is gated by about 14:00 and A/B'd 16:00-19:00.
- Tonight at zero credits, the main session or lane should draft **both** layer files: auction_throttle and the PR07 r-rest correction. Each needs a gate-script draft and a PREREG draft, sealed only after W2 resolves. Whichever candidate the W2 verdict selects can then be gated by early afternoon. This designer writes only inside reserve/wave2/ad_auction/, so the drafts are not written here.
- Risks:
  - Fold refits of the reach law change Opp. S1 should still be positive, since the gain is identity-based.
  - Firing in untested narrow-breadth binding: data/runs has none at 0.1.
  - The inherited open-loop state error.

- P(built and gated by Sun 20:00 | resolved and DR_BUILD) ≈ 0.8 (judgment).
- P(some ad_auction candidate is gated by 20:00 | resolved) ≈ 0.51 × 0.8 + 0.49 × 0.3 (the PR07 fallback, judgment) ≈ **0.55**.

**(10) Credits remaining for ad_auction afterwards.** 50 (extension), or 49 worst case (probe plus fallback). No further ad_auction W2 spending is recommended.

### How the design interacts with the end-of-W1 state

At t = 1310 the run has been at r for 20 steps after B, which was (1.0, 20, 1.0) for 25 steps after C. Spend is 13.85 and falling, the win is 0.275-0.29 (the post-broad elevation), and conversions are 4.58 and draining. The outer bins (0.55-1.0) were depleted by C and B, and the inner bins are partly rested.

- The hold starts at k = 1 with no settling block.
- Under a binding budget the win is set by the identity, so the post-broad r-win elevation does not carry over.
- The reach carry-over is modelled explicitly: the fit-mode state is carried by the observed win to t = 1310.
- The onset transient (k 1-5) is excluded from the label windows. It stays in G_all because the public score counts it.
- The conversion queue is used only by the probe.
- Nothing after W2 depends on the final state, because no W3 exists.

### Reconciliation with the sealed W1 wave-2 order

- W1 fired no wave-2 design rule:
  - DR_A1 fired (i), a build, not (iii), the ≥ 150-step r continuation;
  - DR_B1 and DR_B2 fired a build, not the low-bid ladder;
  - rulings 14 and 15 did not apply.
- PR07 deferred to "wave 2 / Round 7" the reach r-level fix and then the conversion-queue layer. Both are zero-credit builds, not W2 designs.
- This design adds a new W2 question. Its DR_BUILD places auction_throttle **ahead** of the PR07 order for the single Round-7 candidate. The reasons:
  - it is identity-based, with no fitted parameters;
  - its gate is non-vacuous;
  - its exposure-weighted gain is comparable to the r-rest correction (about +0.007 against about +0.007-0.008 at design σ), with lower model risk.

  If DR_BUILD does not fire, the PR07 order stands unchanged. **The main session should confirm this re-ranking.**
- Round 6's recorded idea, "reach r-level first, then the win-map", is refined by §0.3. The D-window compensating error is a post-broad win effect whose public exposure is about 0.1%. Re-attempting the win-map is therefore not proposed.

## 2. Alternatives considered (not sealed)

The table below gives the ten items for each alternative in short form.

| # | experiment | (1) credits | (2) schedule | (3) mechanism | (4)/(5) hypotheses and predictions | (6) candidate | (7) upside | (8) P(resolve) | (9) Sunday | (10) left |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | r continuation, the user's literal "reach recovery level" | 40 | r × 40 from t = 1311 | Settled r level and win decay after broad low-bid exposure | History-free: offset reaches ≥ +0.9 by n_r 41-60 and the win relaxes to ≤ 0.270. History-dependent: offset ≤ +0.4 or win ≥ 0.275. The reach law with win 0.265 goes 13.3 → 11.67. | r-rest correction (fits on the existing 7 replicates either way) | Adds < 0.001. The regime is 0.02-0.16% of bank steps. | ~0.9 (spend σ 0.07, win σ 0.005) | yes, but it changes no decision | 70 |
| A2 | win-map re-attempt | ~70 | (1.5, 20, 1.0) × 30, then r × 40 | Low-bid × broad win and post-broad re-entry | Static map ~0.19, reach-coupled throttle, or chain collapse ~0.05 | win-map plus a post-broad r-win state | Collapse regime is 2-5% of bank steps. The D coupling needs a post-broad win state (~0.1% exposure). | ~0.7 (judgment) | poor: two new pieces plus the PR14 history | 40 |
| A3 | two binding holds (rising and falling) | 100 | T × 60, then (4.0, 10, 0.4) × 40 | Opposite-sign identity drift at a narrow low cap | Identity predicts about −0.025 in the second hold | same auction_throttle | Same as primary. The second hold only sharpens the mechanism label (E102S and the reset pins already cover low-cap binding). | ~0.9 | yes | 10 |

A1 and A3 are the competitive alternatives. The primary is preferred because it answers the only question that changes a Sunday build, at the lowest cost.

## 3. Files

All commands run from `<shadow-lab>` through `bash shadow/run.sh`.

| file | role |
|---|---|
| `w2common.py` | Schedule, thresholds, reach step, `throttle` (the candidate's apply form) |
| `forecast.py` → `forecast.json` | Sealed rows: 5 ledger-hashed models over E103L + W1 + W2, candidate open loop, fit-mode identity, fresh-reset fallback, hypothesis predictions |
| `make_design.py` → `design.json` | Gateway extension design plus the fallback run-design block |
| `evaluate_w2.py --log PATH --out RESULT_W2.json` | Sealed evaluator (extension or run-design log) |
| `selftest_w2.py` → `selftest/selftest_w2.json` | Confusion matrices and INVALID cases; example logs in `selftest/examples/` |
| `work/w01..w14` | Zero-credit evidence: reach residuals, reach-form refits, st3 errors, bank exposure, throttle identity (fit mode and open loop), design scan, offsets vs n_r |

| `rejected_prev_seal/` | The pre-review files (design, evaluator, w2common, selftest, README), kept for audit |

Order: `forecast.py` → `make_design.py` → `selftest_w2.py`. Nothing was sent to any gateway. No git operations were run.

## Review response (r1)

The verdict was "fix", with 1 blocking issue. All fixes are applied, and **actions, credits, start_t and every other threshold are unchanged**. The actions sha is `7e6555…b4`. forecast.json re-ran byte-identical (`54e4af…`).

**Blocking: the H3 band mislabelled strongly coupled throttles. Fixed.**
- H3_no_throttle now requires W_mid ≥ 0.33 **and** W_early ≥ 0.33. H3 predicts W_early 0.411; every H1 variant with offset ≤ +0.06 has W_early ≤ 0.286.
- A new non-build label, **H1_strong**, covers pinned truths with W_early < 0.33, W_mid ≥ 0.33 and D ≥ 0.035. In the selftest it counts as a correct H1 label.
- The perturbed selftest is widened to scale U[0.5, 2.5] and offset U[−0.02, +0.06].
- Result: 0 of 45 H1 grid cells and 0 of 300 perturbed H1 draws are labelled H3. The build rule is untouched: H1_strong cells all had G_all < 0.05 already.
- The evaluator sha256 is updated in design.json and above.

**Minor issues:**
1. **P(DR_BUILD).** Recomputed at 0.51 (range 0.40-0.65; `work/w13_pbuild.py`). That is below the reviewer's 0.6-0.65, and it is reported, not retuned. The thresholds are unchanged.
2. **Fallback and k = 1.** The evaluator probe now reads the first ok row with k ≤ 3. The fallback is allowed only when the extension consumed ≤ 1 credit (the `fallback_allowed` flag). An errored k = 1 call is retried and never releases the guard (runbook in design.json and above).
3. **Spend noise.** The reviewer's empirical resample gives a pinned rate of 0.9975. Noted; not material.
4. **Novelty.** Restated at the top: the coupled drift is already seen on short real holds in both directions, and the 0.013 MAE is in-sample. W2 adds the 60-step depletion-direction hold and an out-of-sample level check.
5. **History.** The candidate_pace (Round 1) and Round-6 win-map history is recorded in (6) and in `design.json → history`.
6. **Re-ranking over PR07.** This still needs main-session approval. Both layer files should be drafted tonight, see (9).
7. **300-step stress.** Now required for every build label, in the evaluator's CANDIDATE specs and in DR_BUILD.

**The skip challenge** (RUN narrowly over SKIP) is accepted as reviewed. At P(DR_BUILD) ≈ 0.51 the experiment still decides between two zero-credit candidates of similar size. SKIP would leave auction_throttle either unbuilt or built without long-hold evidence, which is the power_grid_tcl failure mode. The credits are not transferable.
