# W1-traffic: Wave-1 extension of the traffic long run (E103L)

**Question.** The extension starts from the drained end state of E103L. On settled constant loaded holds, does traffic pass the promoted `traffic_demand_flow` identity, q = ramp x D(toll)? The design tests it in two places: at low ramp (0.1 vs 0.3, toll 0, r service), and under p service inside the layer's guards (ramp 0.3, toll 2.5). It also asks what the two routes pass under p service when admitted demand (~25) exceeds the C_p = 20.16 cap guard.

| | |
|---|---|
| Parent run | `hm6SHBb-9bGE-mRcZgwmCtNaUmm24XeC` (E103L, 1,150 ok rows) |
| Start | t = 1151 (the first action is the 1-step continuation probe) |
| Credits | **170** (cap 175; the 5 unused steps were not padded) |
| `actions_sha256` | `edb7a6279beea84cc0cf013d655a7e4625677e0305cb9c025ca7d969db4dab8d` |
| `forecast_sha256` | `05af58643771c9dd7053ed617dcffe55fbfefda69ea02534303c720aad88d33f` (sha256 of the bytes of `forecast.json`) |
| Promoted chain | st4 = l2v0 + `traffic_empty_gate` + `traffic_demand_flow`, public 0.7094, folder `f5cd9115…` |
| Previous public-verified version | st2 = l2v0 + `traffic_empty_gate`, public 0.6875, folder `4311e83b…` |

## 1. The starting state

- **Ramp and flows.** Ramp has been 0 since t = 1051. Both flows have stayed at or below 0.05 since t = 1065 (maximum 0.007). That is 86 rows, well above the 20-row empty certificate the layers use, so the network is certified empty.
- **Speeds.** Over t 1131-1150 the speeds are 48.89 / 48.25. Route b sits below the fresh 48.9, which is the route-learning plateau memory.
- **Last action.** The APRBS tail ended at signal .244, lane .568, toll .144, freight .963, clearance .239, with ramp 0. Service controls have no effect on an empty network (memo, negative results; OAT block; E102A).
- **Consequence.** There is no APRBS transient to wait out. Step t = 1151 opens an empty network, as E103L's t = 997 aprbs opening did: first exits at +10 (route b) and +12 (route a), steady by about +17.

## 2. Schedule (k = t - 1150)

| Block | k | t | Action (signal, lane, toll, ramp, freight, clearance) | Steps | Decision window |
|---|---|---|---|---|---|
| A_pguard | 1-40 | 1151-1190 | p service: .15, .65, **2.5**, **0.3**, 1.0, 0.0 | 40 | k 31-40 (last 10) |
| B_rlow | 41-75 | 1191-1225 | r service: .5, 0, **0**, **0.1**, .5, 1.0 | 35 | k 66-75 (last 10) |
| C_rmid | 76-110 | 1226-1260 | r service: .5, 0, **0**, **0.3**, .5, 1.0 | 35 | k 101-110 (last 10) |
| D_psat | 111-170 | 1261-1320 | p service: .15, .65, **2.5**, **0.6**, 1.0, 0.0 | 60 | k 141-170 (ages 31-60) |

What each block tests, using st4's deployed D (D0 61.66, D5 23.42, linear):
- **A: the guard premise at p service.** q = 12.76, and q/2 = 6.38 is at most kappa x 0.15 = 7.73, so st4's layer is active here. This is the r5 diag reserve hold 3, taken verbatim.
- **B and C: low-ramp proportionality and D(0).** q = 6.17 and 18.50. Their ratio tests proportionality without needing D(0), and C then gives D(0).
- **D: above the cap.** Demand is 25.1-25.5, which is above C_p, so st4's layer is off. This is the r5 diag reserve hold 4 and lane B's question 2.

## 3. Why this schedule answers the question in 170 steps

The hold lengths come from the recorded time constants:

| Quantity | Value | Source |
|---|---|---|
| Transport delay to first exit | 11 steps (route a, and route b at r service); 15-16 (route b at p service); 18/18 openings | r5 diag residual_structure 4 |
| Unsaturated settle | within 5% of steady by +13-15 (aprbs) and +15-18 (E102B) | r5 lane B real_run_evidence |
| Layer activation | hold age >= 26 (`since_change >= K = 25`) | st4 `predict.py` |
| Settle after a saturated backlog | up to ~61-100 steps | E103L interior hold after the twin-head pulse |
| Steady unsaturated holds | per-route CV 0.00; split 0.48-0.51 | aprbs, interior, E102B |
| Saturated p holds | bursty: P1 ages 31-60 per-route CV 0.66 / 0.85, 13% zero steps; 5-step block totals 17-25 | P1 |

- **Unsaturated holds (A, B, C) are 35-40 steps.** Settling finishes by about +18, the layer is active for 10-15 steps, and the decision window is the last 10 steps. That is the same convention as the layer's own D5 estimator (`D5_win = 10`).
- **The above-cap hold (D) is 60 steps.** Its window is ages 31-60, exactly P1's C_p window (`Cp_win = 30`), so T_D is directly comparable with C_p = 20.16. A 30-step mean is needed because saturated exits are bursty.
- **Order:**
  - **A runs first,** as a clean opening of an empty network under p service. Switching into p service from a loaded r-service state would leave a starved-route backlog: route a would be cut to a 0.15 share with about 100 vehicles in flight.
  - **B and C follow.** Switching from p to r service raises capacity, so the old stock clears within the transit time.
  - **D runs last,** so a possible saturated backlog contaminates no other window.
- **What was dropped.** No block exists only for the toll form. D(0) from C, combined with E103L's D(2.5) = 41.9 and D(4.4) = 27.3 and E102B's D(5) = 23.42, identifies the curvature (H4a / H4b). A should also land on the same D(2.5).

## 4. Hypotheses and predicted signatures

All numbers are window means of the observed rows. Full text, definitions and evidence paths are in `design.json`.

| ID | Statement (short) | Window | Predicted signature |
|---|---|---|---|
| H1_prop | st4 premise: q = ramp x D, proportional down to ramp 0.1, split 0.5 | B, C | TOT_B 6.17 [5.55, 6.78]; TOT_C 18.50 [16.65, 20.35]; ratio 3.00 [2.70, 3.30]; split .45-.55; CV <= 0.2 |
| H2_superprop | admission concave in ramp (gamma ~0.8, the verifier's bound) | B, C | TOT_B >= 7.4 (~8.5); ratio <= 2.6 |
| H3_threshold | sub-proportional / threshold below ramp .45 | B, C | TOT_B <= 4.6; ratio >= 3.6 |
| H4a_linear_D | D linear (memo fit gives D(0) 60.4; st4 uses 61.66) | C | D0_hat = TOT_C/0.3 in [57.4, 64.7] |
| H4b_convex_D | convex D (exp through 41.9 and 23.42 gives D(0) 75; t688 D(1.5) >= 54.5) | C | D0_hat >= 70, i.e. TOT_C >= 21.0 |
| H5_pguard_premise | inside the guards, p service does not saturate | A | each route 5.7-7.0; TOT_A 11.3-14.0; SHA .42-.58; CV <= 0.2 |
| H6_route_learning_split | route learning shifts the starved route's share | A | TOT_A 11.3-14.0 with SHA < 0.42 |
| H7_pservice_saturates_in_guard | p service saturates even at q ~12.7 | A | TOT_A < 11.3 or CV >= 0.4 |
| H8_Cp_is_capacity | C_p = 20.16 is the p-service capacity | D | TOT_D 18.5-21.8; SHA .30-.45 (P1 .383); CV >= 0.4; speed_a <= 15 |
| H9_unsaturated_to_q | C_p was an overload artifact | D | TOT_D >= 23.5; SHA .45-.55; CV <= 0.2 |
| H10_route_a_starved_diversion | route a capped at its 0.15-share capacity, excess diverts to b | D | FA 6.5-8.5; FB >= 14.5; TOT_D >= 21.8 |

## 5. Sealed forecasts (`forecast.json`; window means of flow_a / flow_b, then total)

| Model | A k31-40 | B k66-75 | C k101-110 | D k141-170 |
|---|---|---|---|---|
| st4_best_public (promoted) | 6.38 / 6.38 = **12.76** | 3.08 / 3.08 = **6.17** | 9.25 / 9.25 = **18.50** | 5.06 / 9.09 = **14.15** |
| st2_prev_public | 8.43 / 11.00 = **19.43** | 10.34 / 4.14 = **14.49** | 4.21 / 0.74 = **4.95** | 5.06 / 9.09 = **14.15** |
| r5B_holdflow_floor (Round-5 lane B, one-sided floor, not uploaded) | 8.43 / 11.00 = **19.43** | 10.34 / 4.14 = **14.49** | 7.73 / 7.73 = **15.46** | 5.06 / 9.09 = **14.15** |

- **A, B and C separate the three models sharply.**
  - st4 is the identity.
  - st2 is the corridor base. It is above admitted demand at A and B, and near-empty at C.
  - The floor equals st2 wherever st2 is higher, and is capped at 7.73 per route at C. It stands for the hypothesis that the identity is only a lower bound.
- **At D every model forecasts a total of 14.15.** That is below every physical hypothesis (H8-H10 all give 18.5 or more; no real loaded throughput below 20 has been found, per r5 lane A verify). D is therefore a holdout that the base should fail. Its value is in the decision it drives (DR4), not in separating the models.
- **Speeds are byte-identical across the three models,** because no promoted layer touches them on loaded steps.
- **Rerun.** `forecast.py` checks both uploaded folder hashes against the Production ledger's `built` records. Running it twice gives the identical sha256.

## 6. Decision rules (exact metrics in `design.json`; TOT/SHA/CV/FA/FB defined inline there)

- **DR0a, start-state check.**
  - Condition: TOT(1,6) > 1.0, meaning the network was not empty at the start.
  - Action: exclude k 1-40 from the holdout triage, and evaluate DR3 only if block A is steady.
- **DR0b, ladder steadiness.**
  - Condition: CV > 0.2 in the B or C window.
  - Action: skip DR1 and DR2; wave 2 repeats B and C as 50-step holds.
- **DR1, low-ramp proportionality.** The metric is ratio = TOT(101,110) / TOT(66,75).
  - **2.70-3.30:** keep the st4 layer; no build.
  - **Below 2.70:** flag `traffic_demand_flow` for triage. Round 6 builds v2 with ramp^gamma admission, gamma = ln(ratio)/ln 3.
  - **Above 3.30:** flag it for triage. Round 6 restricts the layer to ramp >= 0.3; wave 2 runs a ramp 0.15 / 0.2 ladder.
- **DR2, D(0).** Evaluated only if DR1 is in band. The metric is D0_hat = TOT(101,110) / 0.3.
  - **58.6-64.7:** keep D0 = 61.66 and the linear form.
  - **Above 64.7:** Round 6 refits D0, switching to the exp form if D0_hat >= 70 and it reproduces E103L's D(2.5) and D(4.4) within 5%.
  - **Below 58.6:** flag for triage (this contradicts the t936 conservation bound); refit D0.
- **DR3, p-service guard premise (block A).**
  - **Premise holds:** TOT 11.3-14.0, SHA .42-.58 and CV <= 0.2. Keep both guards; no build.
  - **SHA out of band:** Round 6 builds a starved-share split variant; flag for triage on holds with min(signal, 1-signal) <= 0.2.
  - **TOT < 11.3 or CV >= 0.4:** flag for triage. Round 6 excludes p-like service (lane >= 0.5 with clearance <= 0.2); wave 2 repeats the hold with clearance 1.
  - **TOT > 14.0 and smooth:** Round 6 moves to a piecewise-linear D.
  - **0.2 < CV < 0.4:** wave 2 repeats block A for 60 steps.
- **DR4, above the cap (block D).**
  - **TOT >= 23.5 and smooth:** Round 6 raises the layer's cap guard from 20.16 to T_D. This unlocks the λ-0.5 interior type and the E102B type, which the deployed guard excludes.
  - **TOT 18.5-21.8:** C_p is confirmed. Round 6 builds a capacity floor: total >= C_p on settled holds with q > C_p, with P1 shares.
  - **21.8-23.5, or 23.5 or more but bursty:** wave 2 runs p-service holds at ramp 0.45 and 0.8.
  - **Below 18.5:** flag for triage; lower the cap guard to T_D.
- **DR4e, per-route shape.** If FA is 6.5-8.5 and FB >= 14.5, the Round-6 capacity rule uses per-route caps (kappa x green share, excess on route b).

## 7. Holdout value and triage

- **Why this is a holdout.** Rows t = 1151-1320 lie beyond every training row. Both deployed folders were fitted with E103L included, and st4's own D0 = 61.66 comes from E103L t936. This extension is the only data that can ever exist beyond t = 1150 on this system.
- **What it tests in the base.** The l2v0 base carries its EMA filters (tau up to 300) through all 1,150 prior steps. The extension therefore also tests the base's long memory at a late horizon.
- **Where st4 and st2 differ.** They differ on 35 steps: k 26-40, 66-75 and 101-110.
- **Pre-registered triage** (`holdout_triage` in `design.json`):
  - The score is S = mean over k 1-170 and over flow_a and flow_b of 1/(1+|e|/sigma), with sigma from `recipes.system_data` (flow_a 9.1184, flow_b 8.0630).
  - delta = S(st4) - S(st2).
  - **delta < -0.02:** flag `traffic_demand_flow` for Round-6 triage.
  - **-0.02 to +0.02:** no action.
  - **+0.02 or more:** the promotion is confirmed on the late horizon.
  - Reported alongside, but never a trigger: the score on the 35 differing steps, and floor minus st4.
- **Limitation.** t <= 1320 is far short of the t > 2000 half of the test score. The steady-hold answers still transfer to late horizons, because an emptied traffic network forgets its history for flows (r5 diag residual_structure 5).

## 8. Fallback (only if the probe is refused)

- **Setup.** One fresh reset, then the identical 170 actions (same `actions_sha256`), with k = step since the reset.
- **No reroll target.** Traffic is FIXED_STATE: the reset randomizes only the four observables, and roads start empty. y0 drives only the roughly 20-step speed-reporting filter, which ends before the first decision window (k = 31).
- **Rules.** The same decision rules and windows apply.
- **Forecast.** It is sealed at execution time, before step 2 is sent:
  `cd <shadow-lab> && bash shadow/run.sh reserve/wave1/traffic/forecast.py --fallback-initial '<reset initial JSON>'`
  This writes `forecast_fallback.json` using the same three folders:

  | Model | Folder sha256 |
  |---|---|
  | st4 | `f5cd9115cd7495952d1b7b892afc1d64874d15b289749d3225924abac86dd536` |
  | st2 | `4311e83b510a794c579920e28bde23e081406730814e23b56b08df7e00b248db` |
  | r5B floor | `203b0818c82942259f958429c0040198b04c82725b0be17c55cb0bdabbc41bdb` |

- **What is lost.** The physics questions are answered the same way. Only the late-horizon character of the holdout is lost.

## 9. Deliberately NOT asked (and why)

- **Long p-hold equilibrium** (memo §7.1: speed_a after 60+ steps at p, where the models range from 1 to 18). The promoted chain does not change speeds, and the question needs 80-100 steps plus a drain. It is left for wave 2 if Saturday shows a speed problem.
- **Crew fatigue vs spillback** (memo §7.2, the toggle-spacing test). Identifying the mechanism changes no promoted layer's decision.
- **Service outside the p envelope** (lane 0.75 / signal 0.1; lane B question 4; lane A question 4). The route guard already excludes signal 0.1 at q > 10.3. If DR3 passes at p service, lane 0.75 goes to wave 2.
- **A dedicated toll-1.5 point** (lane A question 2). D(0) plus the existing D(2.5), D(4.4) and D(5) identify the curvature (DR2 / DR3d).
- **A drain after the load** (lane A question 5, diag H3). That is the gate layer's domain, with low value (diag rank 3).
- **Post-drain plateau speeds and route-learning speed memory** (diag H5). These were ranked lowest-value and would need far more credits.
- **Speed renewal at reopenings** (diag H2). No block was spent on it. The A opening (k 1-20) is a free, unregistered readout.
- **Anything needing a reset or a reroll.** Neither is used on the extension path.

## 10. Files and reproduction

- `design.json`: the sealed design, with exactly the required keys.
- `forecast.json`: the sealed forecasts, rows t = 1151-1320 for three models.
- `forecast.py`: builds the schedule and the forecasts, verifies the folder hashes, and runs the fallback mode. Run it with `bash shadow/run.sh reserve/wave1/traffic/forecast.py`.
- `make_design.py`: writes `design.json` from `forecast.py`'s schedule and the sealed `forecast.json`. Run it with `bash shadow/run.sh reserve/wave1/traffic/make_design.py`.

**Process note.** All computation behind the design and the forecasts ran through `shadow/run.sh`. Early in the session, a few read-only `python3` one-liners that printed JSON structure from Shadow files, plus one string edit of this folder's own `make_design.py` and `forecast.py`, were run with the system Python outside the wrapper. No Production path, credential file or network was touched.
