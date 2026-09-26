# W1-epidemic: Wave-1 reserve design (extension of E103L)

Sealed Friday 2026-09-25, late evening, in the Shadow lab. No credits were spent and no simulator was called.

| | |
|---|---|
| Parent run | `KnF2Hv-k7IQUk7WPSllwZSvwJveUmQGm` (E103L, 1150 ok rows, still the last reset on epidemic) |
| Schedule | t=1151..1280: the reference recovery action r = (closure 0, mask 0, vaccination 0), held for 130 steps |
| Credits / cap | 130 / 130 |
| actions_sha256 | `a522e344e565a297f170b26bad7d2c2e5e85e0260f4fd71e0f33362b8988ddc3` |
| forecast_sha256 | `b2fcd4430b5ee9b2002d443777d39e39171ef99a12e6dd3bdc7f975cadb34ff8` (reran twice: identical) |
| Fallback | W1-epidemic-FB. Fresh reset, then p x40 and r x89 (129 credits), `99861f4d...` |

Files:
- `design.json`: the sealed design, with exactly the required keys.
- `forecast.json`: 5 open-loop forecasts.
- `forecast.py`: deterministic; `--fallback` computes the fallback forecast at execution time.
- `build_design.py`: computes every number and threshold in `design.json` from `forecast.json`, using the same metric code that must run on the observed rows.
- `verify_seal.py`: an independent seal check.
- `make_candidates.py` and `candidates/`: the alternative-hypothesis folders.
- `candidates_parity.json`.
- `fallback_forecast_census_median_ILLUSTRATIVE.json`.
- `work/`: exploration scripts x1 to x7. These are no-credit analyses. x1, x3 and x4 compare the schedule options that were rejected.

## Question

The run is released to r at t=1151. It has just come out of the longest closure-heavy restriction of any run: t=877..1150, with closure 0.50 to 0.88, mask 0 to 0.50 and vaccination 0.0011 to 0.0029, for 274 steps. Which of these does it follow?

1. The promoted st3 SEIRS path. Cases rebound to about 172 near t=1193, then undershoot below the r level of about 103. The trough falls near t=1269, and cases turn back up by t=1280.
2. l1v0's overdamped approach to an r level of about 101 to 113.
3. The larger, earlier rebound predicted by the postponed-gathering backlog variants (brief mechanism C).

This is the audit's priority question for epidemic. It covers the r-hold level late in a run and the behaviour after a combined restriction, and it is the first real test of the st3 SEIRS layer beyond t=1150.

Why this matters:
- r covers 40% of sustained and 76% of recovery synthetic-bank steps (memo section 2; d20 public_weight_proxy).
- No post-wave r-hold longer than 100 steps has ever been observed.
- Every earlier post-restriction r-hold ended at +45, +60 or +100 steps.

## Why this schedule, and why 130 steps (no padding)

**Starting state.** The last APRBS action, (0.88, 0.50, 0.0011), was held for 83 steps. At t=1150:
- Cases are 62.2 and still rising slowly, at +0.39 per step. Beds are 45.6, rising at +0.22 per step.
- SEIRS reads this as susceptibles rebuilding under restriction.
- The models are driven through the full 1150-step history, so the transient is inside every forecast.
- Carry-over at t=1150: st3 is within 0.3 cases, but its beds are 2.9 below the truth. That bias decays with the roughly 14-step bed time constant. l1v0 is +3.4 cases and +1.7 beds.
- Cases respond to actions only from lag 2, and beds from lag 7 (capqueue lane reset identities; diag d6). So t=1151..1152 for cases and t=1151..1157 for beds are fixed by the pre-extension state.

**Time constants from the evidence:**
- Generation time is about 10 steps (incubation about 6.7, infectious about 3).
- Beds follow cases with a 5 to 7 step admission lag and a roughly 14 to 15 step length of stay.
- Rebounds after release peak at +40 to +55 (in-sample: +40 at t=460, +54 at t=670).
- The damped SEIRS oscillation has a period of about 150 steps (P1: trough at t≈85, second peak at t≈170).

**What each block of the 130 steps is for:**

| Steps (k = t-1150) | Serves | What happens there |
|---|---|---|
| k=1 | DR0 probe | Cases at t=1151 are set by the t<=1150 state. A continuous reading is 57.5 to 67.5; any reset reading is at least 101.4 |
| k=1..80 | DR1 | The rebound peak: forecast at k=40 to 45 for every hypothesis |
| k=31..100 | DR4, holdout | The hospital peak: forecast at k=60 to 72. This is the bed identity's one-step residual during the rise and fall |
| k=101..130 | DR2 | The post-rebound undershoot. SEIRS troughs fall at k=113 to 120 across variants. No run has ever reached this window after a rebound |
| k=116..130 | DR2 "turn" | Detects the upturn after the trough. st3 slope +0.115 per step, backlog variants +0.25 to +0.27, l1v0 -0.156 |

At n=120, st3's slope over the last 15 steps would still be about 0, and every model's would be negative. The model-free "turn" read needs about 10 to 15 steps past the latest trough (k=120). That is why the design uses 130 steps and not fewer. Nothing is spent on the settled r level itself, which is still 300+ steps away from this state; wave 2 extends the hold only if DR2 says so.

## Sealed forecasts (open-loop from the E103L reset; excerpt of forecast.json)

| model | t=1151 | 1160 | 1180 | 1193 | 1210 | 1230 | 1250 | 1269 | 1280 |
|---|---|---|---|---|---|---|---|---|---|
| st3_best_public, cases | 62.2 | 90.9 | 155.1 | 172.1 | 151.5 | 111.5 | 88.6 | 82.9 | 84.6 |
| st3_best_public, beds | 42.8 | 44.2 | 71.4 | 97.7 | 117.5 | 107.4 | 84.4 | 69.2 | 64.9 |
| l1v0_previous_public, cases | 70.1 | 96.3 | 134.4 | 141.3 | 136.8 | 123.5 | 110.4 | 102.9 | 101.4 |
| l1v0_previous_public, beds | 47.3 | 53.4 | 75.0 | 88.1 | 98.3 | 99.4 | 92.5 | 83.9 | 79.8 |
| seirs_mechA_lane, cases | 61.0 | 88.3 | 153.2 | 174.7 | 156.7 | 114.0 | 88.4 | 81.4 | 82.6 |
| seirs_mechC_lane, cases | 61.6 | 96.7 | 174.5 | 187.4 | 152.1 | 105.5 | 84.3 | 81.7 | 85.1 |
| seirs_mechAC_lane, cases | 60.0 | 94.3 | 173.7 | 190.5 | 155.5 | 105.7 | 82.5 | 79.0 | 82.1 |

Models:
- **st3_best_public** is `models/release/best_public/epidemic`, folder hash `fd4ca71e...`. It equals the best_known and ledger hash of PUBLIC_0925_1243. It is the promoted chain: l1v0 plus epidemic_seirs, public score 0.7257.
- **l1v0_previous_public** is `models/release/l1v0/epidemic`, folder hash `4928589e...`. It equals the ledger hash of PUBLIC_0924_1202. It is the previous public-verified version, public score 0.5621.
- **seirs_mech{A,C,AC}_lane** live in `candidates/`. Each is the deployed predict.py, byte-identical, with model.json changed in one place: the epidemic_seirs parameter vector is swapped for the sys_epidemic lane's existing all-run fit. That fit is in `lanes/sys_epidemic/m2_mech_none_A_B_C_AB_AC_BC_ABC.json`: A kA 0.11 and tauA 23; C kC 0.08 and release about 148 steps; AC. The deployed apply code already implements A and C. Parity against the lane's own `m2_mech.simulate` over all 1280 steps is exactly 0.0 (`candidates_parity.json`), so these existing candidates are evaluated unchanged. Nothing was refitted.
- **Not included in forecast.json:**
  - The r4/B capqueue layer on st3. It is identical to st3 on the extension (max |diff| 0.0 on both observables; `work/x6_checks.py`), so it does not represent an alternative hypothesis here. It does appear in the fallback forecast.
  - Mechanism B. With no vaccination in the extension it is unidentifiable.

## Hypotheses and predicted signatures (details in design.json)

- **H1, SEIRS none (st3).**
  - Predictions: cases peak at 172.1 at t=1193; beds peak at 118.0 at t=1213; mean cases over t=1251..1280 is 84.2; slope over t=1266..1280 is +0.115.
  - For: in-sample, st3 hit the two earlier rebound peaks within 0.6 to 1.8 cases. The r level of 102.8 is stable across folds (102.1 to 104.0).
  - Caveat: it ran 6 to 8 beds high on the hospital rise of those rebounds.
- **H2, overdamped / L1 (l1v0).**
  - Predictions: peak 141.4 at t=1195; beds 100.2 at t=1222; trough-window mean 104.4; slope -0.156.
  - Against: l1v0 under-predicted both earlier rebound peaks by 19 to 25 cases in-sample.
- **H3, postponed-gathering backlog (lane C / AC).**
  - Predictions: peak 188.5 / 191.0 at t=1190 to 1191; beds 127 to 129; trough-window mean 82.4 / 79.9; slope +0.27 / +0.25.
  - Background: C and AC had in-sample dBIC of -173 and -385 but no out-of-run gain. The memo found no rebound burst after 15 to 30 step closures. A 274-step closure exposure is the largest backlog any run has built.

## Decision rules (pre-registered; thresholds are midpoints between the sealed forecasts)

- **DR0, probe continuity.** Pass if cases at t=1151 fall in [57.5, 67.5] (extrapolation of the last 5 steps: 62.52).
  - Otherwise, or if the gateway refuses the step: stop and run the fallback. That costs 1 + 129 credits, which is still within the 130 cap.
- **DR1, rebound peak.** Maximum cases over t=1151..1230.
  - Peak of 180 or more, and the C or AC score beating st3's by at least 0.005: build the backlog variant in Round 6. This is the existing r4/A sensitivity variant, refitted with the extension and gated against st3.
  - 180 or more without that score advantage: flag epidemic_seirs for triage and refit.
  - 157 to 180: keep st3, no mechanism build.
  - Below 157: flag epidemic_seirs (rebound over-predicted), then refit and re-gate.
- **DR2, undershoot.** Uses the mean cases over t=1251..1280 and the OLS slope over t=1266..1280.
  - Oscillatory (mean ≤ 94 and slope ≥ +0.05): keep st3's r dynamics. Wave 2 does not extend the r-hold.
  - Overdamped (mean > 94 and slope ≤ -0.05): flag epidemic_seirs. Wave 2 continues the r-hold for about 70 steps. In Round 6, refit; build the memo §9.3 hybrid only if it wins on this extension.
  - Anything else is ambiguous: wave 2 continues the r-hold.
- **DR3, r level.** Unless DR2 says overdamped: refit st3's SEIRS (`structure/r4/epidemic/A/layer.fit`, unchanged) on all runs plus the extension rows. If the constant-r equilibrium moves by 3 or more cases from 102.8, gate the refit in Round 6. Otherwise the r level stays at about 103.
- **DR4, bed identity late.** One-step identity residual RMSE over t=1151..1280, using the deployed a, invT and d=7.
  - 0.80 or less: keep. Above 1.00: flag the hospital derivation and refit with the closure-augmented form. Values in between are reported only.
  - For comparison, the in-sample truth RMSE is 0.389 overall and 0.451 / 0.522 on the earlier post-restriction r-holds.
- **DR5, late-horizon calibration.** Flag epidemic_seirs if S_st3 is below 0.92. That is under the worst out-of-run E103L section of the short-run SEIRS fit, 0.9367. Values of 0.93 or more mean no action.

## Holdout value (pre-registered triage)

- **Metric.** The mean over t=1151..1280 of `0.5 * (1/(1+|e_C|/100.564) + 1/(1+|e_H|/40.291))`. The sigmas come from `boot.sd_for('epidemic')['sigma']`. epidemic_seirs replaces both observables, so both are scored.
- **Rule.** Flag st3 if S_st3 < S_l1v0 - 0.02.

Predicted scores under each hypothesis:

| If the truth is | S_st3 | S_l1v0 |
|---|---|---|
| st3 | 1.000 | 0.835 |
| l1v0 | 0.835 | 1.000 |
| A | 0.972 | 0.828 |
| C | 0.923 | 0.793 |
| AC | 0.916 | 0.785 |

These are the only data epidemic will ever have beyond t=1150. The test episodes run 4000 steps, and half the score comes from t>2000. Every model here, and the lane mechanism fits, was fitted on the same 1800 real rows, so all of the forecasts are genuine late-horizon holdouts.

## Fallback (only if DR0 fails)

- **Schedule.** Fresh reset, with an optional reroll to the census median (the same rule as E103L). Then p for 40 steps and r for 89, 129 credits in total.
- **Why this schedule.** It asks the extension's question at the only horizon a reset can reach within the cap. The first wave is held under the reference pulse, then released with barely-depleted susceptibles. That produces a large rebound and then an undershoot below the r level by about t=110.
- **Predictions at the census median (illustrative only):**
  - st3: peak about 209 at t=62, beds about 144 at t=79.
  - Backlog variants: about 198 to 200.
  - l1v0: no rebound, about 148 at t=41. The two disagree strongly: if either were the truth, the other would score 0.615.
- **Why r50/p30/r50 was rejected.** Its cases barely separated st3 from l1v0 (post-release means 49.8 vs 51.2, per the first draft of `build_design.py`), and it could not tell the mechanisms apart.
- **Forecast.** The fallback forecast is recomputed from the actual reset reading before any fallback step, with `forecast.py --fallback`. It uses the same model folders, whose hashes are recorded in design.json, plus the capqueue layer (sha `f4a4fed4...`). The decision rules are nearest-forecast classifications (FR1 rebound peak, FR2 post-rebound level, FR3 triage on t=1..129 and t=41..129), so they do not depend on the illustrative numbers.

## Deliberately not asked

- **The settled r level itself.** From this state it needs 300+ more steps. Wave 2 continues the hold only if DR2 is overdamped or ambiguous.
- **Mechanism A.** It is indistinguishable within 130 steps: agreement with st3 is 0.972, and its peak is within 3 cases.
- **Mechanism B, the vaccine delay.** It is at most 15 steps and unidentifiable; the extension has no vaccination.
- **Other regimes and effects:**
  - clinic-capacity-limited vaccination;
  - the [1,1,0] combined-restriction level, which needs more than 150 steps to settle (memo §8.3);
  - the closure-only and p-hold levels, and the importation floor;
  - initial-state memory, already settled by the twin head;
  - 3-age structure.
- **The capqueue layer.** It is inert on the extension.

## Procedural disclosure

Every computation ran through `shadow/run.sh`, with three exceptions. I ran the host `python3` directly three times:
1. To print the top-level keys of `structure/r5/r5_records.json` (read-only).
2. An empty program, a no-op in a heredoc.
3. A one-line text substitution in this folder's `forecast.py` (it switched the fallback schedule before any sealed artifact was written).

None of these touched Production, the network or credentials. Writes stayed within `reserve/wave1/epidemic/`.
