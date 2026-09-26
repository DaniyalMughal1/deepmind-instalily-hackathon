# W2-traffic (v2): which service controls cap throughput above C_p (the cap-guard question)

**Recommendation: RUN, 100 credits, as THREE separate fresh-reset run-designs (33 + 33 + 34), one experiment.** It produces at most one Round-7 candidate, `tdf_v3`. 0 traffic credits remain afterwards.

v2 applies the adversarial review (verdict "fix"). The single-run v1 design, its evaluator, selftest and forecast are kept for the record in `rejected/`. What changed and why is in "Review response" at the end.

**The finding that frames this design.** Most of traffic's Round-7 value does not need new credits.
- Removing st4's global cap guard (C_p = 20.16) and applying the W1 exp refit makes the layer write on 11.8% more of all mimic steps.
- On those steps the fallback st2 chain predicts a median total flow of 6.3, against a median admitted demand of 24.9.
- So the no-cap form (V0) beats st4 under every capacity hypothesis in the census, except a deep cap of 10 or below at p-like service.

W2 buys two things:
1. Insurance on the regime the gate cannot see. data/runs has no loaded hold with a balanced signal and p-like lane or clearance above C_p (the power_grid_tcl lesson).
2. A small refinement: capacity writes in the cells that do cap.

W2's own expected value (EVSI) is **+0.001 to +0.003 public**. It cuts P(candidate loses publicly) from 3-5% to about 0.5%. **V0 must be pre-built and pre-gated tonight**, so W2 is never the Sunday critical path. Rank traffic W2 on the EVSI and the insurance, not on the candidate total.

## Files

| File | What |
|---|---|
| `design.json` | Master design: execution steps, the three runs, question, hypotheses, decision rules, PREREG obligations, W1 reconciliation. sha256 `72cfed9d9c49a8d986d060780b39937b273320fae53e78b3542c52370921f90b` |
| `design_L.json`, `design_C.json`, `design_P.json` | The three gateway run-design files (`design_id`, `system`, `actions`, `actions_sha256`, `reroll` null, `credits`, `cap`). File sha256: L `c030d48d…58d5`, C `bdf10342…7e60`, P `cd30f382…f52e` |
| `make_design.py` | Writes all four. Asserts bounds (static/kit_meta.json), route-guard slack, window ages, 100 credits in total and each canonical `actions_sha256` |
| `forecast.json` / `forecast.py` | Sealed forecasts per run through the runtime apply path (st4, st2, the V0 preview), y0 check, hypothesis bands. **forecast_sha256 `2b85a784a1f999f09e96c57e9060e094f6e21a7f36f2905f0f387a7b900ce463`** (a rerun is byte-identical) |
| `evaluate_w2.py` | Sealed evaluator, numpy only: `--log-L --log-C --log-P --out`. FULL only if all three runs are valid. sha256 `0a588c1a7b479f92c39d962fa895952df1a76634d5458bd49e53c94c89514f9e` |
| `selftest_w2.py` / `selftest_w2.json` | 250 draws per hypothesis, 50 stress scenarios × 300 draws, gray zone, deep cap, 10 INVALID/CLI cases (`selftest_logs/`). selftest_w2.json sha256 `97b1588239f62399f0e67809996ec4fed697df857ada233622be722606cf64dc` (a rerun is byte-identical) |
| `explore_holds.*`, `exposure.*`, `value.*`, `evsi.*` | Zero-credit evidence census, mimic exposure, gain matrix, value of the W2 information (evsi.json rerun with the v2 P(resolve)). No public score and no data/runs candidate score was computed. |
| `rejected/` | The v1 single-run design and its outputs |

## 1. Exact credits

**100** = 33 (run L) + 33 (run C) + 34 (run P); each run's `credits` = `cap` = len(actions). Traffic has 100, so **0 remain afterwards**.

## 2. Exact intervention schedule

Execution (`design.json` `execution`):
1. `gw.py release-long-run` (permanently supersedes E103L `hm6SHBb-…`; all 100 credits are spent here, so no extension is lost).
2. `gw.py run-design reserve/wave2/traffic/design_L.json`, then `design_C.json`, then `design_P.json`. Each is its own free reset, with reroll null. The order does not matter.
3. After each reset: `bash shadow/run.sh reserve/wave2/traffic/forecast.py --reset-initial <L|C|P> '<initial JSON>'` writes `forecast_reset_<X>.json`. The decision rules use no forecast.
4. `bash shadow/run.sh reserve/wave2/traffic/evaluate_w2.py --log-L … --log-C … --log-P … --out reserve/wave2/traffic/RESULT_W2.json`.

Every step of every run has signal_timing 0.5, toll 0.0 and ramp_metering 0.4. That gives admitted demand q_hat = 0.4 × D0_W1 = **31.067** (D0_W1 = 77.668, measured directly on W1 blocks B and C; ramp ratio 3.006, so admission is proportional; freight does not change demand: W1 A at freight 1 admitted exactly 0.3 × D(2.5) = 12.57). The route guard is slack: q/2 = 15.5 ≤ κ·0.5 = 25.8.

| Run (design_id) | k (since its own reset) | lane_closure | clearance_effort | freight_priority | Steps | Decision window | actions_sha256 |
|---|---|---|---|---|---|---|---|
| L (W2-traffic-L) | 1-33 | **0.75** | 0.5 | 0.75 | 33 | k 19-33 | `fcfcae2420cd865aabab104fbca7f649322c082871b1df75d1b26c5e17bc6e9f` |
| C (W2-traffic-C) | 1-33 | 0.0 | **0.0** | **1.0** | 33 | k 19-33 | `bf81b67c59c10f03bbb424a5f5b1ab4fd9a61d7ce812cae2208a34d03a5a72f3` |
| P (W2-traffic-P) | 1-34 | **0.75** | **0.0** | **1.0** | 34 | k 20-34 | `c058674ce1dd050b084da728570aa1d7de7b6a00c9545a3b92762964cc11c2f3` |

- **Run L is a pure lane test.** Its service is the E103L λ-0.5 interior anchor (lane 0.325 / clearance 0.5 / freight 0.75) with only the lane raised to 0.75, and a more balanced signal. That anchor passed 21 unsaturated and discharged at 34.3. So a capped L can be attributed to lane closure, not to clearance-1 junction starvation (review minor 2).
- **Empty start.** Traffic resets are FIXED_STATE: roads start empty. Real fresh runs have first exits at k 10-12 and reach identity from k ~10-16 (E102B, demand from t 10: first exits t 22, full level t 27, three one-route platoon dropouts of about 6 at t 24/28/32, then smooth at TOT/q 1.000). Windows start at age ≥ 19. Flows at k ≥ 20 are y0-independent in every model (`forecast.json` `y0_check_max_abs_diff_k20plus`: all 0.0).

## 3. The unresolved mechanism

**Is C_p = 20.16 a service capacity, or a route-starvation plateau that the route guard already covers?**
- **Every saturated real hold had signal ≤ 0.255:** P1 20.16, W1 D 20.56 and E103L APRBS 21.1 ×3. The route guard already excludes all of them (q/2 > κ·min(s, 1 − s)).
- **The cap guard's only extra exclusions in data are unsaturated holds:** E103L interior 20.95 at q 21.33, W1 C 23.30, and E102B 23.42. This is the Round-6 diagnosis: the refit lost (S1 −0.0218) because the cap reverted these holds to the chain (rev_contrib −0.022 on the 275 interior steps).
- **Still unknown:** whether lane closure, clearance 0 / freight 1, or only their combination caps throughput when the signal is balanced and q > C_p. That regime covers the V0 new-write steps (11.8% of all mimic steps):
  - lane ≥ 0.4 on 49% of them, clearance ≤ 0.4 on 25%, both on 14%;
  - median signal 0.54;
  - q median 24.9, q90 38.1; 75% of them have q ≤ 31.07.
- data/runs has no hold in this regime, so the §7 gate cannot see it.
- **Hints:** E101A/B backlog discharge at lane 0.65 ran at about 25-28, and E103L t688-707 (signal 0.255, lane 0.455, clearance 0.3, q 37.9) delivered 26.7 total. Both are route-starved, and both point weakly at the gray zone (27.5-31).

## 4. Competing hypotheses (a run is capped if MED < 0.95 q_hat = 29.51 and it is not smooth-low)

**Classification statistic.** MED_X is the window median of flow_a + flow_b. Real unsaturated flows show one-step platoon dropouts of 35-90% of one route (E102B t 24/28/32 after a fresh reset; W1 k37, k85, k89), which a mean-based rule misread badly (stress `lumpy_start` with the mean: 0.03-0.77 correct; with the median: 0.97-1.00). Levels written by the candidate stay window means (TOT_X, SHA_X).

| ID | Statement | L | C | P |
|---|---|---|---|---|
| H1_NO_SERVICE_CAP | C_p is route starvation only; no service cap at q ~31 | no | no | no |
| H2_LANE_CAPS | lane closure caps | cap | no | cap |
| H3_CLEARANCE_FREIGHT_CAPS | clearance 0 and/or freight 1 caps (confounded by design) | no | cap | cap |
| H4_JOINT_ONLY | only lane + crew/freight together caps | no | no | cap |
| H5_EITHER_CAPS | either alone caps | cap | cap | cap |
| H6_DEEP_CAP (qualifier) | a capped run collapses below 14 (gridlock) | | any capped TOT < 14 | |

Priors (judgment, used only for the value estimate): H1 0.30, H4 0.15, H2 0.15, H3 0.10, H5 0.15, deep-cap tails 0.15.

## 5. Sealed predictions (window means per run; `design.json` `hypotheses` carries the same text)

- **Uncapped run:** MED (and TOT) = **31.07, band [29.51, 32.62]**, per-route CV ≤ 0.2, SHA 0.44-0.56. Real unsaturated holds have TOT/q 0.965-1.008. No run inherits a backlog, so v1's "above-band discharge after a capped block" case is gone.
- **Capped run:** MED in **[14, 29.51)**, central 21-27, per-route CV ≥ 0.15. Plateaus: P1 20.16, W1 D 20.56, APRBS 21.1. Lane-0.65 discharge: 25-28. Every real saturated hold is bursty, with per-route CV 0.13-2.0.
- **Smooth-low (not a cap):** MED in [27.96, 29.51) with robust CV (1.4826 MAD / median) < 0.05. This is a common-mode D0 miss or a slow transient, and reads as uncapped with flag IDENTITY_LOW_X.
- **Incumbent st4 forecast** (it writes no W2 step, because q_lin 24.66 > C_p; its flows are the st2 chain): windows L **12.48**, C **12.09**, P **15.01**. All are below every hypothesis's band.
- **V0 preview:** L 21.68, C 21.52, P 23.90 as window means. It writes only from hold age 26 (K 25), then 15.53 per route.

## 6. Candidate under each outcome (exactly one: `tdf_v3`)

**Layer.** `traffic_demand_flow` in the st4 chain. The root l2v0 and `traffic_empty_gate` stay frozen at best-public.
- Form exp, D0 = 77.668 (the W1 hold, G1), D5 unchanged.
- **The global cap guard is removed.** The route guard and K = 25 are kept.
- It replaces flow_a and flow_b on qualifying settled loaded holds only. Speeds and every other step stay the st2 chain.

Service cells (thresholds are judgment, anchored on the λ-0.5 interior hold):

| Cell | Condition | Source |
|---|---|---|
| RR | lane < 0.4, clearance ≥ 0.5 | uncapped (W1 C, interior, E102B, λ-0.5 discharge 34.3) |
| LL | lane ≥ 0.4, clearance ≥ 0.5 | run L |
| CC | lane < 0.4, clearance < 0.5 | run C |
| PP | lane ≥ 0.4, clearance < 0.5 | run P |

- **Uncapped cell:** each route writes 0.5 × q.
- **Capped cell with q > C_X:** route a writes **SHA_X × C_X** and route b writes **(1 − SHA_X) × C_X** (review minor 4). Below C_X each route writes 0.5 × q.
- C_X = TOT_X and SHA_X are W2-held G1 constants.

| Verdict | Candidate |
|---|---|
| H1 (incl. all-smooth-low) | No cell capped: **V0** (exp + no cap guard). The runtime supports it today (`cap_guard: false`, `form: exp`). |
| H2 | LL and PP capped at (TOT_L, SHA_L) and (TOT_P, SHA_P) |
| H3 | CC and PP capped (freight is attributed with clearance, by design) |
| H4 | PP capped |
| H5 | LL, CC and PP capped |
| H6 flag | The capped cell writes the measured level. The PREREG must state the contradiction with the plateau. |
| NONMONOTONE | Literal table, flagged for the verifier, no repair |
| INVALID (any run) | No W2-driven build. V0 (pre-gated) stands on W1 and earlier evidence. |

**Fit.** D0, C_X and SHA_X are fitted only on W1/W2 rows (G1). D5 and κ are fitted per fold as in st4.

**PREREG obligations** (`design.json` `prereg_obligations`):
1. The §7 gate is vacuous for LL/CC/PP; the cell caps rest on W2 alone. Only the V0/RR part is gate-visible (E103L interior, E102B, W1 check).
2. Dose: the lane caps come from lane 0.75, the bound. About 58% of the lane ≥ 0.4 new-write steps have lane 0.4-0.6 (share_lane_ge_0.6 is 0.207 of 0.494), so the cap is conservative there. It binds only when q > C_X; the new-step q median is 24.9.
3. Clearance 1.0 above q 23.42 is unobserved in RR and LL alike. The LL cap is measured at the cell's lowest clearance, 0.5.
4. V0 is pre-built and pre-gated tonight.

## 7. Expected public upside

**Exposure arithmetic** (`exposure.json`, `value.json`; 40 category-mimic 4,000-step schedules, rng 11):
- The candidate writes on 35.1% of steps vs st4's 23.3%, so **11.8% of all steps are new** (recovery-category schedules: 0%).
- On those steps the st2 chain total has median 6.3 (q10 1.2, q90 13.5), against a q median of 24.9.
- The mean per-step gain on those steps is about 0.26 on the 4-observable scale, so the episode gain is about 0.118 × 0.26 ≈ **+0.031 raw** under H1.

Raw gains with a bursty truth (per-route sd 4 on capped steps):

| Truth | V0 | Matched K |
|---|---|---|
| H1 | +0.031 | (V0 is the match) |
| H2 | +0.026 | +0.028 |
| H3 | +0.025 | +0.026 |
| H4 | +0.030 | +0.031 |
| H5 | +0.020 | +0.023 |
| Deep cap 14 | +0.007 | +0.014 |
| Deep cap 10 | +0.002 | +0.012 |
| Deep cap 6 | −0.002 | +0.014 |

For comparison, R6 (the refit keeping C_p) gains +0.003 under every truth.

**Estimate** (`evsi.json`, rerun with the v2 P(resolve) of 0.871). Method: shrink 0.61 (the Round-5 public/S1 ratio), then a bootstrap over episodes × shrink U(0.3, 1.0) × hypothesis prior.

| Candidate | Central | q10-q90 | P(paired gain ≥ +0.005) | P(< 0) |
|---|---|---|---|---|
| W2-informed `tdf_v3` (bursty truth) | **+0.0159** (ideal truth +0.0181) | [+0.008, +0.027] | **0.967** (computed) | 0.0045 |
| V0 built with zero credits | +0.0147 | [+0.005, +0.026] | 0.895 | 0.032 |

- **EVSI of W2: +0.0011 public** (bursty truth) to +0.0030 (ideal truth).
- **Judgment-adjusted central: +0.014.** This is the computed +0.016 cut for transients at hold age ≥ 26 after overloads, q > 34 extrapolation, gray-zone caps and gate/port risk. The reviewer's figure is +0.013.
- **Judgment-discounted P(≥ +0.005): about 0.75.**
- Calibration check: st4's own layer (23% of steps) gained +0.022 publicly; second and third layers have a median of +0.022.

## 8. Probability the experiment resolves the ambiguity

**Selftest** (`selftest_w2.json`; three independent runs from empty per draw; 250 draws per hypothesis).
- **Diagonal:** H1 1.000, H2 0.980, H3 0.984, H4 0.992, H5 0.992. **P(resolve) = 0.990.** Base dropouts are realistic: p 0.02 per step, 25-60% of one route.
- **Capped-level relative error:** median 7.4%, q90 19%. It is biased low (conservative) when the saturated onset from empty is slow (onset width up to 25 steps).
- **Gray zone (C 27.5-31):** H4 0.71, H2 0.59 (v1: 0.57 / 0.43). A misread gray cell gets a cap near q_hat anyway, so the cost is small.
- **Deep cap (C 5-13):** flagged 244/250, pattern correct 250/250.

**Stress** (300 draws each, own seeds; the full table is in `selftest_w2.json` `stress`).

| Variant | Correct |
|---|---|
| Cross-block spillback carry-over / switch at k34 (v1 blocking issue; v1 read 0.63 at 25 steps, 0.01 at 33, 0-0.07 for slow switches) | **cannot occur**: every run has its own reset |
| Progressive within-run spillback, g U(0, 0.3), H2/H3/H4/H5 | 0.990-0.997 |
| Reset transient, capacity form, A U(8, 10), τ 10 / 15 / 20 (H1, H4, H2) | ≥ 0.99 / ≥ 0.99 / 0.95-0.96 |
| Reset transient, reviewer's additive form, τ ≤ 15 or A 8 at τ 20 | 0.98-1.00 |
| Reset transient, additive, A 10 at τ 20 (harshest) | **0.63-0.68** |
| Common-mode D0 shift ×0.93, 0.95, 0.96, 0.97, 1.05 (H1, H4, H2) | ≥ 0.973 (v1 under H1: 0.00 at ×0.93, 0.48 at ×0.95) |
| E102B-like lumpy start: p 0.25 per route-step dropouts (35-55%) for 10 / 15 steps after the first exit, then 0.05 (H1, H4, H3) | 0.98-1.00 / 0.97-0.99 |
| Smooth saturated cap, C U(15, 27.5) | 1.000 |
| Smooth saturated cap in the gray zone, C U(27.5, 31) | 0.58 (H4) / 0.28 (H5) |

Evidence against a slow reset transient:
- E102B from a fresh reset sat exactly at identity (TOT/q 1.000) once its platoon dropouts ended, with no slow drift.
- At W1 k41 a full service switch (lane 0.65 → 0, clearance 0 → 1, freight 1 → 0.5, signal 0.15 → 0.5) at unchanged q left flows at 12.56-12.60 for k 41-51, with no transient at all.

**INVALID handling.** All of these return INVALID with exit 2, and the valid set returns FULL with exit 0:
- truncated run, NaN, duplicate t, header-sha mismatch;
- sent-action mismatch, **missing sent row** (review minor 5), missing header;
- L/C logs swapped (caught by the header exp_id), missing file.

**Discounted: 0.990 × 0.88 = 0.871** (the 0.88 is judgment). It covers:
- the gray zone;
- the residual slow-additive-transient case;
- freight/clearance confounding in run C;
- the judgment cell thresholds.

The reviewer's independent estimate for the three-reset form is about 0.85.

## 9. Can it be built, gated and uploaded Sunday?

**H1 / smooth-low outcomes (about 35-45%, judgment).** V0 is supported by the runtime unchanged. **Pre-build and pre-gate it tonight** by cloning the Round-6 lane scripts s02-s09 with `cap_guard: false`. On Sunday only the PREREG fill and the verifier remain: about 1-1.5 h after the data sync.

**H2-H5.** These need a cell-cap extension of the `traffic_demand_flow` apply (about 30-40 lines: a cell lookup plus the SHA split) in the Shadow layer and the Production runtime, plus parity. About 4-5 h on Sunday, or about 2-3 h if the patch and parity tests are written tonight.

**Tonight, at zero credits:**
- `layer.py` with a `cell_caps` option ({cell: (C, SHA)}) and the runtime patch;
- parity tests;
- the PREREG template, with the held constants filled mechanically from RESULT_W2 `candidate.held_constants_G1`;
- the gate, stress and audit scripts;
- the pre-gated V0.

**Risks:**
- the §7 gate is blind to LL/CC/PP;
- the audit's A2 literal-criterion issue (Round-6 AD1) recurs on revert holds;
- there is only one A/B slot, 16:00-19:00.

P(candidate gated before the Sun 20:00 freeze) ≈ **0.68** (judgment: about 0.85 on the V0 branch, about 0.6 on the patch branches; the reviewer's figure is 0.65). A candidate gated before the freeze can still use the Mon/Tue promotion windows.

## 10. Credits remaining for traffic afterwards

**0.**

## Interaction with the end-of-W1 state

- **The W1 end state.** The long run ends in W1 block D, a saturated p hold. Route a has a backlog of about 330 vehicles, and speed_a is 11.7 and still falling.
- **Why an extension is worse.** From there every block would read backlog discharge, and congestion hysteresis could make an uncapped service read as capped. A flush costs about 20 steps with uncertain completion.
- **Why v2 is cleaner.** It uses three resets, so no run sees the W1 state or another run's state. Releasing the guard forfeits nothing, because all 100 credits are spent here.
- **What is lost.** The late-horizon character of the rows. The layer's writes are time-invariant on settled holds, and W1 (t 1151-1320) remains the late-horizon check.

**Alternatives** (not sealed):
- A single run L → C → P (v1, in `rejected/`): P(resolve) about 0.72-0.74 under carry-over.
- An extension from t = 1321 with a 20-step flush: P(resolve) about 0.75 (judgment); shorter windows, and it still inherits the W1-D backlog.
- A P-only run (34 credits): shows whether the worst case caps, but not which cell.

## Reconciliation with the sealed W1 wave-2 pick

The W1 precedence picked **W2_lane075**: a p-service hold at lane 0.75 inside st4's guards (q ≈ 12.8, signal 0.15). This design **deviates** from it.

What it keeps:
- lane 0.75 (the bound), in runs L and P.

What it changes:
- demand above C_p at a balanced signal.

Why:
1. W1 DR3a already confirmed the in-guard p premise at lane 0.65 (TOT/q 0.965, CV 0.11).
2. The Round-6 diagnosis moved the open question to the cap guard.
3. The in-guard lane ≥ 0.65 exposure is small next to the 11.8% of steps the cap guard decides.

The W1 pick is answered **a fortiori** if max(TOT_L, TOT_P) ≥ 1.05 × C_p = 21.17. The evaluator reports this as `w1_pick_lane075_answered`.

## Review response

| Review item | Action |
|---|---|
| **BLOCKING: carry-over between blocks inside one run** | **Fixed as required.** The design is now three sealed fresh-reset run-designs, W2-traffic-L/C/P (33/33/34 actions; signal 0.5, toll 0, ramp 0.4, reroll null), each with its own reset and `actions_sha256`. Windows are k19-33 / k19-33 / k20-34. The "clean_X" and "uncapped after a capped block" branches are dropped. The identity check (R in [0.95, 1.05]) applies to every uncapped run, and START ≤ 1.0 applies per run. `evaluate_w2.py` takes three logs (all FULL or INVALID). The selftest adds progressive spillback and slow reset-transient variants (both forms) (§8). Total 100 credits, 0 remaining. |
| Minor 1: global D0 miss / smooth-low rule | **Adopted, slightly generalised.** The rule is per run: MED in [0.90 q_hat, 0.95 q_hat) with robust CV < 0.05 reads as uncapped and sets IDENTITY_LOW_X, plus IDENTITY_LOW_D0_TRIAGE when all three runs match. The per-run form also protects H2/H4 under a D0 miss and catches most slow transients. Its cost is gray-zone smooth caps (0.58 / 0.28). D0 stress ×0.93-1.05 now reads ≥ 0.973. |
| Minor 2: L confounds lane with clearance 1.0 | **Fixed.** Run L now uses clearance 0.5 / freight 0.75 (the λ-0.5 anchor's service), so L differs from a known-uncapped service only in lane. The clearance-1 gap is stated in the PREREG obligations. |
| Minor 3: dose | Stated in the PREREG obligations (conservative cap on lane 0.4-0.6). |
| Minor 4: split | Adopted: SHA_X is held per capped cell as a G1 constant, and the candidate writes SHA × C / (1 − SHA) × C. |
| Minor 5: missing sent row | Fixed: every ok row needs a matching sent row, otherwise INVALID (selftest case `missing_sent_row_C`). Duplicate sent keys and swapped logs are also INVALID. |
| Minor 6: §7 gate vacuous for cell caps | Stated in `design.json` `prereg_obligations`, in the evaluator output (`candidate.gate_visibility`) and in §6. |
| Minor 7: V0 off the critical path | Adopted: pre-build and pre-gate V0 tonight (§9). |
| Minor 8: t688-707 gray-zone hint | Noted in §3. The gray-zone read improved to 0.71 / 0.59 with independent runs (v1: 0.57 / 0.43). |
| Minors 9-10 (fluid queue, noise) | Noise levels are unchanged. **One addition found while re-checking the data:** E102B's fresh-reset start shows one-route platoon dropouts of about 50% (t 24/28/32), larger than v1's absolute 1.5-3 dips. With the sealed mean rule, an E102B-like start misread H1 49-97% of the time. v2 therefore classifies on the window **median** with a MAD-based CV, uses realistic relative dropouts in the base generator, and adds the `lumpy_start` stress (0.97-1.00 correct). |
| New in v2 (not requested): robust classification | See above. The window mean still gives the capacity level written by the candidate. |
