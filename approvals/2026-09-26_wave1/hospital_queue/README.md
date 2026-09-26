# W1-hospital_queue: Wave-1 extension design (sealed Fri 2026-09-25, not spent)

**Spend:** 150 credits out of a 175 cap. The hospital_queue reserve is 270, so 120 stay for wave 2. Nothing has been spent. No simulator was called.

**Parent run:** E103L `EY7Rg8zAuWKuEVcS3g0KSG-97l3l9eVC`, continued from t=1151 with no reset. The fallback (a fresh reset) is used only if the one-step continuation probe is refused.

| File | sha256 | Role |
|---|---|---|
| `design.json` | `f6c77c5374684bab23f96a9d16fd9d712e7336b5dd3707c445021d9af1957191` | sealed schedule, hypotheses, decision rules, triage, fallback |
| `forecast.json` | `71b21147d0274a48147fc66539569179bc02d49e8fc486088f91b35e7ca1078e` | sealed open-loop forecasts, t1151-1300 |
| `forecast.py` | `2f95b0d1a4b616bdad4df71c26b5175af6436bcd606e5aa36b8193e48950430f` | produces forecast.json; deterministic (rerun gives identical bytes); `--fallback` mode for the reset case |
| `evaluate.py` | `76612f8a9ae8acb171c7aa9304df3f4cff59dd0c77995f2eb5526cbf77e23a20` | the sealed computation of every decision metric and the triage (dry-run tested) |
| `build_design.py` | `296ef3e3ec7b1d9f55d31ae5826715d4f4627f224453e0b169d66e6bcb164d93` | writes design.json from forecast.py's schedule, so the schedule and forecast cannot drift apart |
| `work/` | | exploration scripts and outputs cited as evidence (`w01`-`w08`), plus the dry-run logs |

Actions sha256 (formula as specified): `9710ef242efdab01d7b63d878766124a3bb505ae5f8917b71e677551fe3797df`.

## Question

The extension holds a queue that is already full (arrivals exceed capacity). It differs from the settled E103L reference hold in one control only, diagnostic_allocation. The reference is staffing 7.83, elective 5.05, urgent 0.6, overtime 0, follow-up 1, dg 0.4, which settled at W 84.9 / Q 309.9 / D 3.853 over t1041-1124. Two things are asked:

- Below dg 0.4, is capacity (settled discharges) proportional to dg (assessment-limited), flat, or rising? Flat is what the deployed chain and mbenv's C_hi extrapolation assume.
- At these new, lower-capacity operating points, does the settled wait keep the E103L Little constant c = W·D/(Q − floor), which is about 1.09-1.20?

This is the audit's priority for this system: "a third Little's-law operating point at dg < 0.4; wait is the worst observable". It is also the reserve question that three independent Shadow analyses each put first:
- the Round 4 scout: "the single most valuable use of hospital_queue's reserve";
- the Round 5 diagnostician: a 230-credit design;
- Round 5 lane B: 210 credits.

The stakes:
- **Exposure.** dg < 0.4 covers 19-40% of test-like steps, and no real step has ever gone below dg 0.4 (`work/w02_ref.out`).
- **The chain assumes flat.** The deployed root clamps its inputs to the trained range. Its forecast at dg 0.25/0.10 is within 2.3 W / 10.2 Q / 0.24 D of the same schedule at dg 0.4 (`work/w04_ranges.out`).
- **mbenv also assumes flat.** Its capacity bound uses m(dg) = min(max(dg, 0.4), 1 − dg), which is flat below 0.4.
- **Wait is where the error would show.** Wait is the worst observable (0.0988 of the 0.26 points lost in S1). The chain's wait output is clipped at 144.4, yet under an assessment-limited line the settled wait at dg 0.1 would be about 340.

## Start state and schedule

The long run ends inside its last APRBS section. Over t1125-1150 the action is (7.83, elective 19.87, dg 0.414, 0.6, 0, 1). The system is already settled and full: over t1131-1150, W 86.3 / Q 313.9 / D 3.67 (`work/w01_tail.out`).

The last action differs from the reference hold t986-1124 only in elective (19.87 vs 5.05) and dg (0.414 vs 0.4). The reference hold is the same staffing, with overtime 0 and follow-up 1, and 139 steps long. That tail changed D by only −0.1 and Q by +3.5.

So the extension returns every control to the exact reference action (float-identical) and moves dg alone:

| Block | Steps | t | Action (staffing, elective, dg, urgent, overtime, follow-up) |
|---|---|---|---|
| B1 | 60 | 1151-1210 | (7.828753, 5.050245, **0.25**, 0.6, 0, 1) |
| B2 | 90 | 1211-1300 | (7.828753, 5.050245, **0.10**, 0.6, 0, 1) |

### Why this answers the question within 150 steps

- **The queue stays full under every hypothesis.** Inflow is 11.50 + 5.05 = 16.55. Capacity at this staffing is 3.85, and at most 5.8 even under H_T. So D reads capacity directly (the mbenv windowing rule, Q > 100 throughout).
- **The extension starts full.** A fresh reset would need about 15 fill steps first; continuing avoids that.
- **No confounds.** Staffing and overtime do not change, so there is no orientation lag (the ~10-step lag after staffing step-ups, memo §3) and no fatigue source. Follow-up (null effect) and urgent priority are at their reference values.
- **Hold lengths come from measured time constants.**
  - *Discharges* settle within about 10-30 steps of an action change (`work/w05_truncfit.out`, 10-step block means). The D windows therefore skip the first 20 steps (B1) and the first 30 steps (B2).
  - *Wait* relaxes exponentially with tau 26.3 (interior hold) and 29.0 (reference hold) (`work/w02_ref.out`). The two taus match despite D 6.07 vs 3.85, so the lag is in time, not in patient count.
  - *The pre-registered wait asymptote fit* (k ≥ 16) recovers the known settled wait of both real holds within 1.6% from a 60-step hold and within 0.6% from a 90-step hold (`work/w05_truncfit.out`).
  - *B2 is the longer block* because its wait step is the biggest: about 136 → 341 under H_A, against 86 → 136 in B1.
- **The order is monotone (0.4 → 0.25 → 0.10).** The smaller wait step comes first and the extreme point gets the longest block. If the run were interrupted after B1, B1 alone still separates H_A (ρ 0.625) from H_F (ρ 1).
- **Two dg levels, not one.** The mbenv v2 bound has to hold over all of [0.1, 0.4]. dg 0.10 alone would leave its mid-range validity to an assumption (rule R2).
- **No padding.** The design uses 150 steps, 25 under the cap. There is no r tail and no second staffing level (see "Not asked" below).

## Hypotheses and predicted signatures

Windows:
- D1, Q1 = means over t1171-1210; D2, Q2 = means over t1241-1300.
- ρ = D / 3.853 (the reference D).
- W_inf = asymptote of the exponential fit of wait on t1166-1210 (B1) and t1226-1300 (B2).
- c = W_inf · D / (Q − 22.664).

Numeric illustrations are in `work/w06_hyp.out`.

| Id | Statement | Predicted signature |
|---|---|---|
| H_A | Assessment-limited: capacity is proportional to dg (mbenv's own min(dg, 1−dg) continued below 0.4). The same form reproduces the treatment side (dg 0.75 at staffing 20: 7.2 real vs 6.1-7.4). | D1 1.9-2.9 (2.41); D2 0.6-1.4 (0.96; ρ2 ≤ 0.45). Q 300-325. With H_L: W_inf1 120-155 (136), W_inf2 290-400 (341). Wait passes 96.3 (never observed) about 7 steps in, and the chain's clip 144.4 just after t1211. |
| H_F | Flat below dg 0.4. This is the chain's own forecast. | D 3.3-4.4 (ρ 0.85-1.15); Q 300-320; W 78-94. Sealed st2 forecast: D 3.60 / 3.81, Q 330.6 / 301.2, W 100.9 / 84.2. |
| H_T | Rising (treatment-limited at 0.4), the alternative named in the R5 diagnostician's reserve question. | ρ1 ≥ 1.15 and ρ2 > 1.15 (D2 about 5.8); W_inf2 < 75. mbenv's bound is violated only if an 8-step D mean exceeds 5.910. |
| H_L | Little transfers: c ∈ [1.00, 1.30] (settled E103L range 1.09-1.20), wait tau ≤ 60. | c1, c2 about 1.14 in every block where D moved. |
| H_Lx | Little does not transfer at low capacity. | c outside [1.00, 1.30] (a wait saturating near 150 gives c2 = 0.50), or tau_B2 > 60. |

## Sealed forecasts (`forecast.json`)

Each model is imported by path and called as `predict(E103L initial, 1,150 header actions + 150 extension actions, context)`. Only the last 150 rows are kept.

| Model (folder sha256) | B1 D-window W / Q / D | B2 D-window W / Q / D | B2 last-20 W / Q |
|---|---|---|---|
| best_public_st2 (585abcc3…, promoted: l2v1 + mbenv) | 100.9 / 330.6 / 3.60 | 84.2 / 301.2 / 3.81 | 81.2 / 298.3 |
| st4_rdrain (5f8ca4c3…, public 0.6692, not promoted) | identical to st2 | identical to st2 | identical |
| l2v1 (8ffdd259…, previous public-verified) | 100.9 / 332.4 / 3.60 | 84.2 / 299.5 / 3.81 | 81.2 / 293.7 |

- **All three models forecast H_F.** Wait and discharges are identical across them.
- **st4 is byte-identical to st2** because rdrain engages only on reference-action r steps.
- **mbenv changes only the B2 queue.** It lifts it to its pin, 298.3.
- **Their starting point is already off.** In-sample over t1131-1150 the chain gives D 2.23 and Q 323.5, against a real 3.67 and 313.9 (`work/w03_look.out`).
- **No other candidate applies.** No existing Shadow candidate embodies H_A or H_L and can be evaluated unchanged:
  - the R5 lane B envelope and the R5 H3-B coupled wait act only on r segments;
  - the diagnostician's H1 wait envelope is a diagnostic, not a folder.

## Decision rules (sealed; computed by `evaluate.py`)

| Metric | Threshold | Consequence |
|---|---|---|
| ρ2 = mean D t1241-1300 / 3.853 | ≤ 0.45 | **H_A:** build mbenv v2 in Round 6 (refit with these rows, dg_lo 0.1; proportional m(dg) below 0.4). |
| ρ2 | 0.45-0.85 | Build mbenv v2 with a piecewise m(dg) through dg 0.10 / 0.25 / 0.40 (1.10 margin). |
| ρ2 | 0.85-1.15 | **H_F:** keep incumbent mbenv; no capacity build. |
| ρ2 | > 1.15 | **H_T:** no tightening; record the rising law. |
| max 8-step mean D (block-aligned windows) | > 5.9097 | Flag hospital_queue_mbenv for triage (bound violated below dg 0.4). Round 6 removes its dg < 0.4 D clip and lift first. |
| dev = ρ1 − (ρ2 + 0.5(1 − ρ2)), only if ρ2 < 0.85 | \|dev\| ≤ 0.12 / > 0.12 / < −0.12 | mbenv v2 interpolation: linear / upper step envelope (concave) / linear (convex). |
| c_b (asymptote fit), in blocks with tau ≤ 60 and ρ outside [0.85, 1.15] | all in [1.00, 1.30] | **H_L:** build the Round 6 settled-wait layer: W = EMA_0.888 of c(Q − floor)/EMA_tau(D) at pinned states, with c fitted on 4 settled points. |
| same | any outside | **H_Lx:** no Little-based wait layer; wave 2 spends nothing more on Little points. |
| ρ1 and ρ2 | both in [0.85, 1.15] | Little test uninformative. Wave-2 design: staffing-2.5 pinned hold (R5 lane B leg 2), about 80 steps. |
| tau_B2 | > 60 | Wave-2 design: continue dg 0.10 for 60 more steps before any wait build. |
| max W over t1151-1300 | > 144.42 | Flag the chain's wait clip. Any Round 6 wait layer must be allowed to go above it. |

## Holdout triage and holdout value

**Pre-registered triage metric.** For each model, the mean per-step score 1/(1 + |e|/σ) over t1151-1300 on mbenv's own observables, queue and discharges. The σ values are Production's `recipes.system_data` pooled SDs: Q 105.712, D 4.7106 (W 26.851).

**Comparison and flag.** The promoted best_public_st2 is compared with the previous public-verified l2v1. mbenv is flagged for triage if st2 scores more than 0.02 below l2v1. Secondary check: st4 − st2 on queue must be exactly 0; anything else flags an st4 runtime defect.

**Predicted outcome.** st2 − l2v1 is +0.006 under every hypothesis, so no flag is expected. The real test of mbenv's extrapolation is the capacity rule and the bound rule above, not this score.

**Holdout value.** These are the first real data beyond t=1150, a genuine late-horizon open-loop holdout for every promoted model. The promoted chain's all-observable score is predicted at:
- 0.875 under H_F (wait 0.773);
- 0.712 under H_T;
- 0.651 under H_A (wait 0.346).

`evaluate.py` reports per-observable and all-observable scores for all three models.

## Fallback (only if the continuation is refused)

**Schedule (165 credits, ≤ 175, from a fresh reset, no reroll).** No reroll is needed: y0 is forgotten within about 12 steps for Q and D and about 40 for W (memo §4).

| Block | t | Action |
|---|---|---|
| F0 fill | 1-15 | same action at elective 20, dg 0.25 (fills the queue to its pin) |
| F1 | 16-75 | dg 0.25 |
| F2 | 76-165 | dg 0.10 |

**Rules.** The metrics, thresholds and consequences are the same, with windows relative to F1/F2 (listed in `design.json`). Caveat: D_ref comes from E103L, which had a different history.

**Forecast.** It is computed at execution time from the reset's initial observation, before step 1 is sent:

`bash shadow/run.sh reserve/wave1/hospital_queue/forecast.py --fallback '<initial json>'` → `forecast_fallback.json`

The script asserts the three folder sha256s recorded in `design.json`. The script sha256 is also recorded there.

**Evaluation.** `evaluate.py --mode fallback --log <run>`.

## Deliberately NOT asked

- **r-drain / drain history / orientation after low staffing.** The Round 5 drain law (st4) scored only +0.0023 publicly. Here it is inert: there is no r step. The extension ends full after a long, overtime-free, low-staffing history, which is exactly the start state a wave-2 drain or orientation test would need, at zero fill cost.
- **Staffing < 5.** This is the runner-up in both the R4 scout and R5 lane B, at 4-21% of test-like steps. It is pre-wired as the wave-2 design if the Little test is uninformative.
- **Other open mechanism questions.** These are not asked:
  - returning case mix / follow-up (evidence against within 90 steps);
  - fatigue and overtime spacing;
  - urgent priority at saturation;
  - elective work content;
  - dg > 0.4.

## Execution notes

- The first extension step (t1151, B1 action) is the continuation probe.
- Before sending, verify the actions against `actions_sha256`.
- Afterwards run `bash shadow/run.sh reserve/wave1/hospital_queue/evaluate.py --log <continued run jsonl> --out reserve/wave1/hospital_queue/evaluation.json`. It refuses to run if any sent action differs from the sealed schedule.

**Process disclosure.** All computation ran through `shadow/run.sh`. A few read-only inspections of JSON text, and one text edit of `forecast.py`, used the system `python3` outside the wrapper. They touched no Production path, no network and no numerics.
