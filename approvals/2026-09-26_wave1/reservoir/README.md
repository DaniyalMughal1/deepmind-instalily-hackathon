# W1-reservoir: continue E103L into the low-level regime (130 credits, cap 130)

Sealed Friday 2026-09-25 night, for Saturday 08:00. Revised the same night after the independent review (see
"Revision after review" at the end). Nothing here has touched a simulator.

| item | value |
|---|---|
| parent run | E103L `9AsXuHKf546Ms6dWmfriFJPCIE6f26ck` (1,150 ok rows, still the last reset on reservoir) |
| extension | t = 1151..1280: p (12, 8, 1, 0) x 55, then corridor midpoint (7, 4, 0.5, 0.5) x 75 |
| actions_sha256 | `f9937b1d842ca196fc4011bbff8cc56a46c535294bade925c7e9abc24755f66f` (unchanged by the revision) |
| forecast_sha256 | `1095d38b0ed47ad4ddee6fec3e7474e718f413adc3e14cae9f3cb1c1979fc9c1` (forecast.json, unchanged by the revision) |
| models sealed | best_public = st1 `30b93c92...9efd09b5ba` (matches models/best_known.json), previous public-verified l2v0 `decb1134...a48799` |
| sealed code | decision_metrics.py `c6c4950c...6f05` (unchanged), schedule.py `decd25f1...` (unchanged), forecast.py `ca574fce...` (revised: more recorded hypotheses, q_change skip) |
| fallback | fresh reset rerolled to level 400-430, same two blocks (40 + 89 = 129 steps), forecast computed at execution time |

## 1. Question

Below the lowest level the reservoir has ever been operated at (656), does the real system still follow the promoted
st1 `reservoir_sf` balance? That means three things: loss proportional to volume (c·L), linear outlet capacity
15.228 + 0.00753 (L − 800), and no dead pool. A second question rides on the same steps: is st1's late-horizon quality
bias a release-driven slow state or a level-driven one?

Why this matters for the score:

- **Level below 650 has never been operated.** Every level below ~650 in the data comes from reset fills at r. The
  test episodes go much lower: st1 minimum levels are 232 to 529 on the r4 scout's test-like 4,000-step schedules.
  st1 sends every request ≥ ~11 to a capacity-bound equilibrium near 240, and the midpoint to about 247 by t ≈ 3,000.
  Both numbers are pure extrapolation of c·L and of the linear capacity law. Round 1 valued this regime at about 0.04
  reservoir score. The r4 scout found a 0.03-0.08 score spread between capacity/fouling fits that the data could not
  separate. Tonight's r6 check (r04) puts the score-scale disagreement of the alternative capacity laws below 662 at
  0.035 (√-head), 0.055 (constant capacity) and 0.061 (dead pool at 300) over all mimic categories.
- **The st1 "late_drift: level" stress flag is not physics.** Tonight's check (structure/r6/checks/reservoir_drift/r01)
  reproduced it as a bookkeeping artifact: st1 metrics carry no `sigma_proxy`, so the flag used sigma = 1 and a −1.3
  drift tripped it. The real late-horizon question is the one above: where deficit schedules settle.
- **Quality is already off.** On E103L t1101-1150, st1 quality (which is l2v0's output, untouched by the layer) is
  +0.018 too high. The scout reported +0.016 for t ≥ 1085.

## 2. Why this schedule answers it in 130 steps

**Starting state.** E103L ended with 202 ticks of the same APRBS request, 11.44 = 10.50 + 0.93 (depth 0.62). Aeration
was 0.38, then 0.089 for the last 65 ticks. The level was falling about 1.0 per tick, from 924 to 715 (reading 714.96).
st1 tracks that tail well: level bias +0.77, outflow −0.003.

**Transient from the last action.** A request of 20 makes delivery capacity-bound at the very first step (14.6 at
L ≈ 713). The only transients are:

- the bank-storage lag (τ_G = 10 in st1, 22-30 in the memo);
- the 4-tick quality relaxation;
- the mechanism-C re-aeration dip at the hold start (aeration goes from a 120-tick mean of 0.048 to 0.5).

All are handled: the bank lag is inside every sealed prediction, the capacity reference skips j = 1, the quality bias
skips 5 steps, and q_change skips the first 15 hold steps.

**Continuity probe.** The first extension step (j = 1) is the 1-step probe and is also a p step. It is accepted as a
continuation only if |level − 712.6| ≤ 20 and |inflow − 11.13| ≤ 0.50 against the sealed st1 forecast. st1's residual
on E103L t1101-1150 has sd 4.45 (max 9.3) on level and sd 0.056 (max 0.16) on inflow; a silently reset state would
read level 400-600. If the check fails, nothing more is sent on the extension and the fallback runs.

**Block D, p x 55 (j = 1..55).**

- The drain moves 2.6 to 4 per tick and maps capacity(L) from about 713 down to 557 (st1 forecast).
- 557 is below 576, the lowest level with exact delivery on record (E101B, request 10). It is also 100 below the lowest
  operated level and 105 below 662, the lowest level with an observed capacity-bound delivery (r6 r04).
- The p-approach time constant is about 1/(c + cap1) ≈ 115 ticks, so the drain is still fast at step 55.
- 55 is the minimum length that ends the drain below 576 under st1: 50 steps end at 580. The extra 5 steps also lift
  the √-head curvature signature from −0.25 to −0.32.

**Block H, midpoint x 75 (j = 56..130).**

- This is the same action as the E103L interior hold (t121-420), so the loss law is compared at two levels under an
  identical action.
- Request 11 is below capacity, so delivery is exact.
- The leak metric spans exactly one river-clock period (68 ≈ P = 67.75). That cancels the ±22 clock-driven level
  oscillation and the bank-exchange oscillation, which otherwise bias any sub-period window by up to ±0.14.
- Adding 7-reading endpoint means (noise SE 0.033) gives 75 steps, the minimum.
- The block does not wait for the bank transient. Its effect is sealed in each hypothesis (H1 −0.077, H2 −0.143), and
  the keep band covers both.
- No hold can reach the deficit equilibrium, because the leak time constant is 1/c ≈ 850 ticks. The design measures
  the local rate law instead, and that law fixes L* = (inflow − request)/c.

**Every step is read by a metric:**

- j = 1: the continuation probe (continuity rule), which is also a p step.
- j = 2..11: C_ref.
- j = 46..55: C_low (curv).
- j = 1..55: the floor run.
- j = 56..130: the leak window and the hold shortfall.
- j = 71..130 (hold steps 16..75): q_change.
- j = 6..130: the quality bias.
- All 130 steps: the holdout.

**Probe outcome.** If the gateway answers t = 1151 on the parent run and the continuity rule passes, j = 2..130 follow
as sealed. If it refuses, or the continuity rule fails, the fallback runs. It has 129 steps, so a refused-but-charged
probe still fits inside 130.

## 3. Hypotheses and predicted signatures

Numbers come from `hypothesis_paths.json`, produced by `forecast.py` and deterministic. They are simulations of recorded
hypotheses, not models and not accuracy claims.

| id | source | D_leak | curv | C_ref | drain end | other |
|---|---|---:|---:|---:|---:|---|
| H1 st1 balance (promoted) | best_public model.json | −0.077 | 0.000 | 0.000 | 557 | hold level −0.41/tick, outflow 11.00 |
| H2 memo bank parameters | level_openloop.json `bank` | −0.143 | 0.000 | 0.000 | 550 | |
| H3 constant loss ≈ 1 | memo §2.1, §7 | **+0.252** | 0.000 | 0.000 | 547 | hold level −0.72/tick, minimum 492 |
| H4 √-head capacity | adv v04 H_sqrt | −0.074 | **−0.322** | −0.232 | 572 | last-10 p outflow 13.13 vs 13.59 |
| H5 fouling τF 1000 | r4 scout fouling_exposure.json | −0.072 | **−0.244** | **−0.731** | 590 | ident fit (fmax 0.286): C_ref −1.029, curv −0.326 |
| H6 fouling τF 200 | r4 scout fouling_exposure.json | −0.081 | +0.003 | −0.306 | 558 | on the −0.30 edge (see §7) |
| H7 dead pool at 576 > Ld > drain minimum | PLAN §8 "dead pool" | n/a | n/a | n/a | stalls | p outflow < 12.0 for ≥ 3 steps, or hold shortfall ≥ 0.30 (all non-floor paths ≥ 12.29 and 0.00) |
| H8 r6 constant capacity below 662 | r6 r04 LAWS, r05 | −0.081 | **+0.641** | 0.000 | 549 | last-10 p outflow 14.19; minimum 518 |
| H9 r6 √-head below 662 | r6 r04 LAWS | −0.075 | **−0.274** | 0.000 | 561 | |
| H10 r6 dead pool at 300 | r6 r04 LAWS | −0.050 | **−1.967** | 0.000 | 585 | p outflow < 12 for 7 steps, hold shortfall 0.42 |
| H11 r6 leak frozen below 487 | r6 r04 LAWS | −0.077 | 0.000 | 0.000 | 557 | identical to H1 here (minimum 525 > 487) |
| S12 fouling_ident fits (sensitivity) | r4 fouling_ident.json + τF200 bank terms | −0.084 / −0.077 / −0.070 | +0.225 / −0.149 / −0.326 | −0.242 / −0.549 / −1.029 | | τF 100 / 400 / 1000 |
| HQ1 st1 quality (= l2v0) | forecast.json | | | | | quality ≈ 0.929 flat, q_change +0.0002 |
| HQ2 release-driven EMA_300 | mechanism_signatures.json | | | | | ≈ 0.909, q_change +0.0009, st1 bias −0.0199 |
| HQ3 level-deficit EMA_1000 | a08 rival (quality_slow.json) | | | | | q_change **−0.0135**, st1 bias −0.0274 |

Noise standard errors, from 2,000 draws with the memo's noise sds: D_leak 0.033, curv 0.015, C_ref 0.010, quality bias
0.0004, q_change 0.0022 (hold steps 16..75). With the realistic outflow scatter of 0.04, curv SE is 0.023 and C_ref SE
0.016 (review power_check).

The same D_leak metric on the recorded in-range interior hold (t126-404, L 782-909) gives −0.013, −0.098, −0.067 and
−0.106; st1's own path gives −0.088, −0.095, −0.089 and −0.083. These anchor values are computed by `forecast.py`
(`hypothesis_paths.json` → `anchor_E103L_interior_hold`). So the metric is validated in range.

What separates what:

- `curv` alone cannot tell a √-head law (H4, H9) from long-memory fouling (H5). C_ref separates them, and the Round-6
  refit chooses between the recorded forms.
- A **positive** curv means capacity falls more slowly than st1's linear law below 656. Two recorded forms give it:
  the r6 constant capacity below 662 (H8, +0.641 with C_ref 0) and a flatter fitted slope (S12 τF100, +0.225 with
  C_ref −0.242). The consequence is therefore a capacity refit that includes the flattening form, not a commitment to
  one form.

**Every recorded path through the sealed rules (extension):**

| path | D_leak | curv | C_ref | leak | capacity | fouling | floor |
|---|---:|---:|---:|---|---|---|---|
| H1 st1 | −0.077 | 0.000 | 0.000 | keep | keep | no fouling | no floor |
| H2 memo bank | −0.143 | 0.000 | 0.000 | keep | keep | no fouling | no floor |
| H3 constant loss | +0.252 | 0.000 | 0.000 | build a + cL | keep | no fouling | no floor |
| H4 √-head (v04) | −0.074 | −0.322 | −0.232 | keep | refit (steeper) | no fouling | no floor |
| H5 fouling τF1000 | −0.072 | −0.244 | −0.731 | keep | refit (steeper) | fouling build | no floor |
| H6 fouling τF200 | −0.081 | +0.003 | −0.306 | keep | keep | wave-2 (edge) | no floor |
| H8 r6 const cap | −0.081 | +0.641 | 0.000 | keep | **refit incl. flattening** | no fouling | no floor |
| H9 r6 √-head | −0.075 | −0.274 | 0.000 | keep | refit (steeper) | no fouling | no floor |
| H10 r6 dead pool | −0.050 | −1.967 | 0.000 | keep | refit (steeper) | no fouling | floor build |
| H11 r6 leak frozen | −0.077 | 0.000 | 0.000 | keep | keep | no fouling | no floor |
| S12 τF100 | −0.084 | +0.225 | −0.242 | keep | refit incl. flattening | no fouling | no floor |
| S12 τF400 | −0.077 | −0.149 | −0.549 | keep | ambiguous, wave-2 | fouling build | no floor |
| S12 τF1000 | −0.070 | −0.326 | −1.029 | keep | refit (steeper) | fouling build | no floor |

## 4. Decision rules (pre-registered; code in `decision_metrics.py`, sha256 `c6c4950c...6f05`)

| metric (on observed rows) | threshold | consequence |
|---|---|---|
| continuity (j = 1) | \|level − 712.6\| ≤ 20 and \|inflow − 11.13\| ≤ 0.50 | Continuation accepted. Send j = 2..130 as sealed. |
| continuity (j = 1) | otherwise | Not a continuation. Send no more extension steps, do not score the probe row, run the fallback (129 credits). |
| D_leak | −0.21 ≤ D ≤ −0.01 | Keep the st1 leak/bank law. No build. |
| D_leak | ≥ +0.08 | Round 6: build reservoir_sf v2 with loss = a + c·L, refit on all runs + the extension, gate S1/S2 with the extension as holdout. Flag st1 level on deficit schedules. |
| D_leak | ≤ −0.25 | Round 6: refit the bank-storage terms (k, τ_G, G0) and the leak. Flag st1. |
| D_leak | in between | No build. Wave-2 runs the low-reset schedule (L ≈ 340-415, where H1 and H3 differ by 0.53 and H11 reads +0.08..+0.11). |
| curv | **−0.08 ≤ curv ≤ +0.08** | Keep the linear capacity law. |
| curv | **≥ +0.16** | Round 6: refit the capacity law on all runs + the extension over the recorded forms **including the flattening / constant-below-662 form** (r6 r04) and a free slope, and gate S1/S2 with the extension as holdout. Re-run the r6 r04 exposure and r05 equilibrium checks on the refit (const-cap empties the reservoir at R = 20). Flag st1 level on capacity-bound deficit schedules. |
| curv | **+0.08 < curv < +0.16** | No build. Wave-2 runs the fallback low-reset p probe, where const-cap reads C_abs +2.01..+2.23 with curv_fb +0.136..+0.138. |
| curv | ≤ −0.16 | Round 6: refit the capacity law (linear, √-head, r6 √-head, r6 dead pool, r6 const-cap, r4 fouling forms) with the extension, and gate. Re-run the r6 exposure check on the ~240 capacity-bound equilibrium. |
| curv | −0.16 < curv < −0.08 | No build. Wave-2 low-reset p probe. |
| C_ref | ≤ −0.45 | The fouled offset is larger than any E103 pulse (−0.04..−0.27). Round 6: build the r4 fouling capacity variant, which is now identifiable, and gate. |
| C_ref | **−0.30 ≤ C_ref ≤ +0.30** | No fouling build. |
| C_ref | −0.45 < C_ref < −0.30 | No build. Wave-2 p probe after an aerated hold. |
| C_ref | **> +0.30** | No recorded hypothesis predicts it. Flag st1's in-range capacity law for triage; Round 6 refit cap0/cap1 with the extension, gate. |
| floor | run ≥ 3 or shortfall ≥ 0.30 | Round 6: build a floor into reservoir_sf. Flag st1 level on every deficit schedule. |
| floor | otherwise | No floor. Keep st1. |
| bias_st1 and q_change | bias ≤ −0.010 and q_change **≥ −0.005** | The bias is confirmed and **not level-driven**. The release attribution rests on the memo §1.5 forward split (EMA_300(release) MAE 0.0051 against 0.0176 for a time-only drift and ≥ 0.015 for level deficit), not on this block. Round 6: build the release-driven quality stock (EMA_τ(release), τ 250-300) on top of st1; the gate must also beat a time-only drift variant. |
| bias_st1 and q_change | bias ≤ −0.010 and q_change **≤ −0.009** | Build the level-deficit quality variant instead. |
| bias_st1 | \|bias\| < 0.005 | Keep st1 quality. |
| bias_st1 and q_change | any other combination | No build. Wave-2. |

Bold marks what the revision changed. How each metric is computed:

- **continuity.** The level and inflow readings at j = 1 (t = 1151) against the sealed st1 forecast (712.6, 11.131).
- **D_leak.** Hold step h = j − 55. The loss is `loss_hat = (A − B + Σ_{h=5..72}(inflow − outflow)) / 68`, where A is
  the mean level over h = 1..7 and B the mean level over h = 69..75. Then `D_leak = loss_hat − 0.0011755 × mean level
  over h = 4..72`.
- **curv.** On the p steps, r_j = outflow_j − (15.2285 + 0.0075285 (L_{j−1} − 800)), where L_{j−1} is the previous
  level reading. j = 1 uses the E103L t1150 reading, 714.962. Then `curv = mean r over j 46..55 − mean r over j 2..11`,
  and `C_ref = mean r over j 2..11`.
- **floor.** Two numbers: the longest run of p steps with outflow < 12.0, and the mean of 11.0 − outflow over hold
  steps whose level is below 576.
- **bias_st1.** Mean over j 6..130 of (quality − st1 quality). **q_change** is
  `quality_hold_slope(rows, 55, skip=15)`: the OLS slope of quality over hold steps 16..75 (j 71..130), times 59.

Spacing from noise: the curv thresholds ±0.08 sit ≥ 3.5 SE (0.023) from H1's 0.000; +0.16 sits 2.8 SE below S12 τF100
and 21 SE below H8. q_change: HQ2 (+0.0009) is 2.7 SE above −0.005 and HQ3 (−0.0135) is 2.0 SE below −0.009.

## 5. Holdout value

These are the first reservoir data ever taken beyond t = 1150. The open-loop forecasts of both deployed folders are
sealed in `forecast.json` (t1151-1280 from the full 1,150-step history).

- **Holdout triage** (the reservoir_sf layer's own observables: level, inflow, outflow), only if the continuity rule
  accepted the continuation:
  - Metric: the mean per-step score 1/(1 + |e|/σ). σ comes from Production `recipes.system_data`: level 108.19,
    inflow 1.579, outflow 4.323.
  - Comparison: st1 against l2v0.
  - Flag: reservoir_sf goes to triage if S(st1) − S(l2v0) < −0.02.
  - Predicted delta under every recorded hypothesis, including the r6 laws and the S12 sensitivities: +0.17 to +0.28.
    l2v0 has no capacity notion. It forecasts level 768 → 696 → 792 and outflow 12.3/9.2, against st1's
    713 → 557 → 525 and 14.6/11.0.
  - Quality cannot move this delta, because st1 quality is l2v0 quality. The quality rules decide quality.
- **Inflow clock.** The extension also checks the river-clock phase at t ≈ 1280 for free.

## 6. Fallback (only if the continuation is refused or fails the continuity rule)

- **Reset.** Fresh reset, rerolled to a target level of 415, accepting 400-430 with up to 300 tries. The census q10
  is 419.6, so roughly 1 reset in 5 to 10 lands there.
- **Schedule.** p x 40, then midpoint x 89, for 129 credits.
- **Question.** The same low-level balance question at L ≈ 340-415, a regime visited so far only during reset fills at r.
- **Rules.** Written with thresholds in `design.json`; predictions for every recorded path over the whole reroll band
  (L0 400/415/430) are listed there. Noise SEs: D_leak 0.033, C_abs 0.0055, curv_fb 0.0086 (0.014 with outflow
  scatter 0.04).
  - Leak (D_leak over reset steps 55..129): keep for −0.15 ≤ D ≤ +0.06 (H1 −0.026..−0.022). Build a + c·L at ≥ +0.20
    (H3 +0.49..+0.52). Bank refit at ≤ −0.25. In between: no build, wave-2 repeats a low hold for a second window
    (H11 leak frozen below 487 reads +0.08..+0.11).
  - Capacity: C_abs = mean residual over p steps 6..40, and curv_fb = C_abs − mean residual over p steps 6..15 (the
    within-drain change; both from the same sealed `capacity()` call).
    - Keep for −0.35 ≤ C_abs ≤ +0.60.
    - C_abs ≤ −0.45: capacity refit over the recorded forms (v04 √-head −1.28..−1.17, r6 √-head −1.04..−0.91, r6
      dead pool −4.77..−4.34, exposure τF1000 −0.60..−0.54, ident τF1000 −0.96..−0.88).
    - −0.45 < C_abs < −0.35: no build, wave-2.
    - C_abs > +0.60 and curv_fb ≥ +0.10: capacity flattens below 662 (r6 const-cap: C_abs +2.01..+2.23, curv_fb
      +0.136..+0.138). Round 6 capacity refit including the flattening form, gate, re-run the r6 exposure and
      equilibrium checks.
    - C_abs > +0.60 and curv_fb ≤ +0.02: clean-screen capacity above st1's fouled compromise that falls as the screen
      fouls (exposure τF200 +0.81..+0.84 with −0.076..−0.075; ident τF100 +1.91..+2.00 with −0.112..−0.108). Round 6
      build the r4 fouling variant, gate.
    - C_abs > +0.60 and +0.02 < curv_fb < +0.10: capacity refit over all recorded forms; the refit picks the form.
  - Floor: hold shortfall ≥ 0.30 (r6 dead pool 1.14..1.22; √-head and fouling forms ≤ 0.14).
  - Quality: holdout only. A reset's release history is too short to identify the slow state.
- **Every recorded path through the fallback rules:** st1, H3 (leak build), H11 (leak ambiguous) keep capacity;
  v04 √-head, r6 √-head, r6 dead pool (plus floor build), exposure τF1000 and ident τF1000 go to the capacity refit;
  r6 const-cap goes to the refit including the flattening form; exposure τF200 and ident τF100 go to the fouling build;
  ident τF400 (C_abs +0.10..+0.12) stays in the keep band, so the fallback cannot see it (the extension's C_ref can).
- **Forecast at execution time.** Run
  `bash shadow/run.sh reserve/wave1/reservoir/forecast.py --fallback-initial '<initial json>'` before any fallback
  step is read. It asserts the sealed folder hashes and the fallback actions_sha256
  (`1e5d3dff...fdb65e5`), then writes `forecast_fallback.json`. The forecast script's sha256 is recorded in
  design.json (`fallback_fresh_reset.forecast_script_sha256`).

## 7. Deliberately NOT asked

- **Refill at r after the drain** (memo §7 step 3, confirmation of mechanism A). Mechanism A is already rated strong
  (0.85) and is in st1, and no decision depends on it.
- **Mechanism C re-aeration dip.** It is not asked, and it is kept out of the quality metrics. The hold switches
  aeration from a 120-tick mean of 0.048 to 0.5, which could produce the memo's −0.004 to −0.009 dip at 5-15 ticks;
  q_change therefore starts at hold step 16. The evidence is 2 events of −0.009 and no layer is proposed.
- **Mechanism B irrigated-land return.** It is probably inactive. Irrigation is held constant within the hold and
  equals the in-range anchor.
- **Fouling removal by aeration.** That needs a second p probe after an aerated hold. Wave-2 runs it only if C_ref is
  ambiguous. H6 (τF200) sits on the −0.30 edge, so it lands in "no fouling" or wave-2; neither is a wrong build.
- **The r6 leak frozen below 487 (H11).** The extension never goes below 518, so it cannot see it. The fallback can
  (+0.08..+0.11 against st1's −0.03..−0.02) but only at the ambiguous level, which sends it to a wave-2 second window.
- **Spill crest / soft cap.** Rejected in Round 3, and small.
- **Levels below about 520.** Those belong to the fallback / wave-2. Also quality or level beyond t = 1280: the slow
  states have time constants of 250-1,000 and 850 ticks.
- **The stress flag itself.** It is an artifact (see §1).
- **Alternative model folders.** No existing Shadow candidate embodies these alternatives. For reference:
  - `structure/reservoir/candidate/reservoir` is the sf1 build, identical to st1 within 1e-6.
  - The r4 scout built no fouling layer.
  - The adv √/dead-pool truths and tonight's r6 laws are sensitivity simulations.

  So forecast.json seals only st1 and l2v0. The alternatives appear as recorded-hypothesis simulations in
  `hypothesis_paths.json`.

## 8. Files and reproduction

| file | role |
|---|---|
| `design.json` | sealed design (built by `build_design.py`) |
| `forecast.json` | open-loop forecasts of t1151-1280 from st1 and l2v0, with Production folder hashes |
| `forecast.py` | produces forecast.json and hypothesis_paths.json (deterministic; `--fallback-initial` for the fallback) |
| `decision_metrics.py` | every pre-registered metric; the same code runs on the forecasts now and on the observed rows later |
| `schedule.py` | the only definition of both schedules |
| `hypothesis_paths.json` | recorded-hypothesis paths, all metrics on every path, noise SEs, in-range anchor, fallback predictions over the reroll band |
| `build_design.py` | writes design.json from the sealed outputs (no retyped numbers) |
| `review/` | the independent review (REVIEW.md and its check scripts) |
| `work/` | scratch exploration (power and length checks, revision checks); not part of the design |

Reproduce from the Shadow root:

```
bash shadow/run.sh reserve/wave1/reservoir/forecast.py
bash shadow/run.sh reserve/wave1/reservoir/build_design.py
```

Two reruns after the revision gave an identical forecast_sha256 (`1095d38b...9fc9c1`), hypothesis_paths.json
(`9bb77b67...`) and design.json.

## Revision after review

The reviewer (review/REVIEW.md) returned verdict "fix" with one blocking issue. The actions and forecast.json are
unchanged: actions_sha256 `f9937b1d...755f66f` and forecast_sha256 `1095d38b...9fc9c1` were recomputed and match.
decision_metrics.py and schedule.py are unchanged. forecast.py, hypothesis_paths.json, design.json, build_design.py and
this README changed.

**B1 (blocking): the capacity-curvature rule was one-sided, so the r6 constant-capacity law was filed as "keep".**

- *Extension rule, fixed.*
  - Keep is now two-sided: −0.08 ≤ curv ≤ +0.08.
  - curv ≥ +0.16 now means a Round-6 capacity refit over the recorded forms including the flattening /
    constant-below-662 form and a free slope, a gate, re-running the r6 r04/r05 exposure and equilibrium checks, and
    flagging st1 level.
  - +0.08 < curv < +0.16 goes to wave-2: the fallback low-reset p probe, where const-cap reads C_abs +2.0..+2.2.
- *Recorded hypotheses, added.* H8 const-cap-below-662 (curv +0.641, C_ref 0, D_leak −0.081, drain end 548.6,
  minimum 517.5), H9 r6 √-head-below-662 (curv −0.274), H10 r6 dead-pool-300 (floor run 7, shortfall 0.42) and H11 r6
  leak-frozen-below-487 are now simulated by `forecast.py` from the r04 LAWS. Their numbers match review/power_check.json.
  The r6 check files are in the evidence list.
- *Found while fixing B1.* The r4 fouling_ident τF100 fit (a flatter capacity slope, cap1 0.0042) also gives a
  positive curv (+0.225, C_ref −0.242). So positive curv is not unique to const-cap, which is why the consequence is a
  refit that includes the flattening form, not "build const-cap". The fouling_ident fits are recorded as sensitivity
  S12. They are partial thetas: the τF, fmax, cap0 and cap1 come from the fit, and the bank terms come from the τF200
  exposure theta, which reproduces the τF200 ident fit exactly.
- *Fallback, fixed.* "C_abs ≥ +0.60 means fouling build" no longer decides alone. Magnitude does not separate the
  forms: const-cap gives +2.01..+2.23, but ident τF100 gives +1.91..+2.00. The within-drain change of the residual
  does separate them. curv_fb is the same sealed `capacity()` call's `curv`: const-cap +0.136..+0.138, fouling forms
  −0.11..−0.01, noise SE 0.009.
  - Positive C_abs with curv_fb ≥ +0.10 goes to the refit including the flattening form.
  - Positive C_abs with curv_fb ≤ +0.02 goes to the fouling build.
  - Positive C_abs with curv_fb in between goes to a refit over all forms.
- *Other gaps closed while there.*
  - The fallback capacity rule had no consequence for −0.60 < C_abs < −0.35, where exposure τF1000 sits
    (−0.60..−0.54). The refit threshold is now −0.45, with −0.45..−0.35 ambiguous.
  - The fallback leak rule and the extension C_ref rule were one-sided, so both now have explicit lower and upper
    branches.
  - Every recorded path's outcome under the revised rules is tabulated in §3 and §6.

**Minor issues:**

1. *Mechanism-C confound on q_change.* Fixed. q_change now uses `quality_hold_slope(rows, 55, skip=15)`, i.e. hold
   steps 16..75. The dip bias drops from +0.0065 to 0.000. The thresholds are rescaled to the 60-step window: release /
   not-level at ≥ −0.005, level-driven at ≤ −0.009 (HQ2 +0.0009, HQ3 −0.0135, SE 0.0022). §7 no longer claims there is
   no aeration switch.
2. *"Release-driven" means "not level-driven".* Fixed in the consequence text. It now says the release attribution
   rests on the memo §1.5 forward split (MAE 0.0051 vs 0.0176 for a time-only drift), and that the gate must also beat
   a time-only drift variant.
3. *No sealed continuity check.* Added as the first two decision rules: |level(t1151) − 712.6| ≤ 20 and
   |inflow − 11.13| ≤ 0.50, otherwise stop and run the fallback. The residual sds used to set them are sealed in
   `hypothesis_paths.json` (`model_metrics.best_public_st1.in_run_resid_last50`).
4. *H6 on the C_ref edge.* Kept. It is now stated in H6's signature and in §7; neither outcome is a wrong build.
5. *Anchor citation.* Fixed: H1 cites `hypothesis_paths.json` → `anchor_E103L_interior_hold` (computed by forecast.py),
   not r02.
6. *H5 fit choice.* The fouling_ident τF1000 fit (fmax 0.286, cap1 0.0109) is now simulated (S12). It gives C_ref
   −1.029 and curv −0.326, the same rule outcome as H5, and H5's signature says so.
7. *Weaker leak alternative.* No change. The extension cannot resolve a leak frozen below ~656 beyond "ambiguous →
   wave-2". The recorded r6 leak-frozen-below-487 (H11) is invisible to the extension, and in the fallback it goes to
   a wave-2 second window.
