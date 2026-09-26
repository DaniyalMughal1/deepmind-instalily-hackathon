# W2-hospital_queue: Wave-2 design (planning only, zero credits spent)

**Recommendation: RUN, 120 credits (all remaining). EXTENSION of E103L from t = 1301. Nothing has been sent.**

The design tests one new mechanism: the dg-dependent saturated queue level that W1 found by accident. It is not a variant of the rejected Saturday remedy (R6[1]). The design replaces the staffing-2.5 hold that the sealed W1 precedence ordered; see "Reconciliation" below. **The main session has to decide whether to accept that replacement.**

| File | sha256 | Role |
|---|---|---|
| `design.json` | `17d8bcb92d8b88064a91f8a98eb8a22954a3d75d04a3b89fac164d15db2af05b` | gateway design (EXTENSION), 120 actions, hypotheses, decision rules, constants |
| `forecast.json` | `ba25b8d143e059911ea0918071c1b52bd70fdcb1b2242e254ef0aba1f85ca637` | incumbent st2 forecast t1-1420 (E103L + W1 + W2) + sealed hypothesis predictions |
| `evaluate_w2.py` | `0a1c353721aca4dc4191f6f96628567e545d0a40a521227cfb912f590a4d335b` | sealed evaluator (asserts the two hashes above) |
| `make_design.py` | `19113c993659b2336a06538bede6767749e84ba972b6ba59a17ae0f9f13a1ec7` | writes design.json |
| `forecast_w2.py` | `37e99ac723884bd319b07c5a5395cbf85cfa9761170564e63f37dc67e1751b3b` | writes forecast.json (reuses the sealed W1 forecast.py helpers; folder hash asserted) |
| `hyp_model.py` | `ce3ca159ae1a824226eba3f9668b585db8dbcdcc55adc7c493c8aa2d31fed20f` | per-hypothesis generative model (forecast centres, selftest draws) |
| `selftest_w2.py` → `selftest/selftest_w2.json` | `96bf7b03…` → `9c9e90b9…` | confusion matrices, stress, misspecified worlds, 13 CLI validation cases |
| `work/w01`-`w04` | | exploration: real saturated points, test-like exposure, B1 fits and noise, upside matrix |

actions_sha256 `13ec151c8d0cb01117f243e4af0a453f52fd526beb37f04d85e054c0c60b3916` (gateway canonicalisation, recomputed and asserted). All three generators are deterministic, and reruns give identical bytes.

Execution:
- Send with `gw.py extend design.json`. The first step (t1301) is the continuity probe:
  `bash shadow/run.sh reserve/wave2/hospital_queue/evaluate_w2.py --log <segment> --probe`
  - PROCEED continues the run.
  - STOP (|dQ| > 40 or |dW| > 20 vs t1300) sends nothing more.
- Then: `bash shadow/run.sh reserve/wave2/hospital_queue/evaluate_w2.py --log <segment> --out reserve/wave2/hospital_queue/RESULT_W2.json`

## Why this is a new mechanism, not another variant of the rejected remedy

**The W1 observation.** No hypothesis was sealed for it (analysis.json `wave2_note`). At staffing 7.83 and elective 5.05, dg 0.10 moved the settled saturated state:
- queue 310 → 159;
- wait 85 → 42;
- discharges stayed at 3.49 (ρ 0.91).

**What the rejected R6[1] remedy did.** It removed mbenv's discharge clip and its lower-envelope lift at dg < 0.4, which let the l2v1 root speak. The root has no dg < 0.4 mechanism: its late queue at the W1 point is 265 against the real 157 (RESULT.json). So R6[1] could never produce the halving. That is why its materiality was tiny (H 0.00227). Its F4 failure came from exposing the root's discharges at staffing ≤ 6.

**The mechanism tested here** is a level law for the saturated queue (and, via Little, the wait) as a function of dg:
- it leaves discharges and mbenv's clip untouched, so F4 does not apply;
- it moves the queue by about 140 at the W1 point, so it is material.

**The incumbent at the W1 point** (forecast from reset, work/w02):

| Observable | Predicted | Observed | Error | Per-step score |
|---|---|---|---|---|
| queue | 301 | 159 | 1.34σ | 0.43 |
| wait | 84 | 44 | 1.51σ | 0.40 |

A correct level law would score about 0.95 on both.

**Exposure.** On 400 category-mimic 4,000-step schedules (the Saturday audit generator and seeds), 14.1% of steps have dg < 0.4 with the incumbent saturated (queue ≥ 250):

| Category | Share of steps |
|---|---|
| sustained | 8.0% |
| order | 21.2% |
| recovery | 0 |
| composition | 27.3% |

The median dg on those steps is 0.26 (`work/w02_exposure.json`).

**What is unresolved** is the form of the law. W1 has one staffing level only, so a dg-only law and a law in the diagnostic capacity x = staffing·dg are identical on W1. A flow-balance law is also consistent with W1. These forms disagree by 40-150 queue units across the test-like staffing and elective range. Building from W1 alone would mean guessing the form. If the effect does not carry to other staffing levels, the candidate loses −0.009 to −0.014 (synthetic, below).

## The ten items (one experiment; PRIMARY = design.json)

### (1) Exact credits
120. This is all of hospital_queue's remaining 120, and cap = 120.

### (2) Exact intervention schedule
Every control is the W1 B2 action (the same floats as sent at t1300) except staffing 15.0 and dg:

| Segment | t | Steps | staffing | elective | dg | urgent | overtime | follow-up |
|---|---|---|---|---|---|---|---|---|
| S1 | 1301-1360 | 60 | 15.0 | 5.0502451322972775 | **0.10** | 0.6 | 0.0 | 1.0 |
| S2 | 1361-1420 | 60 | 15.0 | 5.0502451322972775 | **0.25** | 0.6 | 0.0 | 1.0 |

Bounds are asserted from `static/kit_meta.json`: staffing [1, 20], dg [0.1, 0.8]. The full 120-row list is in design.json.

### (3) Unresolved mechanism
At dg < 0.4 with a saturated queue (inflow 16.56 > capacity), what sets the settled queue level? It could be:
- dg alone;
- diagnostic capacity staffing·dg;
- a balance that falls when discharges rise;
- or nothing that carries beyond staffing 7.83.

The same answer sets the wait, via Little.

### (4) Competing hypotheses
- **H_cap:** the level is a function of dg only (cap-like admission), independent of staffing, discharges and inflow. At dg 0.4 the saturated pin is already staffing-independent in the data: 310-328 at staffing 5-20 (`work/w01_sat_states.out`).
- **H_diag:** the level is a function of x = staffing·dg, piecewise linear through the W1 points:
  - x 0.78 → 159;
  - x 1.96 → 207 (B1 fit);
  - x 3.13 → 310.
- **H_bal:** flow balance, inflow − D = r(dg)·(Q − floor), with r(0.10) = 0.0958 (W1 B2) and r(0.25) = 0.0665 (W1 B1 fit).
- **H_null:** the halving does not carry to staffing 15. The queue returns to the dg-0.4 pin; the incumbent predicts 299 / 278.

### (5) Sealed predictions
Metrics are window means:
- Q1 / D1 / W1 over S1, t1331-1360;
- Q2 / D2 / W2 over S2, t1391-1420.

| Hypothesis | Q1 centre | Q1 band (rule) | Q2 centre | Q2 band (rule) | Wait (Little, c 1.0-1.25) |
|---|---|---|---|---|---|
| H_cap | 159.0 | [(Q1c_bal+159)/2 ≈ 141, 173) | 207.3 | [175, 255] | ~22 / ~26 |
| H_diag | 188.5 (205 if linear) | [173, 245) | 309.9 | ≥ 265 | ~27 / ~38 |
| H_bal | 22.66 + (16.555 − D1)/0.0958 (122 at D1 7.0) | < (Q1c_bal+159)/2 | 22.66 + (16.555 − D2)/0.0665 (164 at D2 7.56) | ±30, < 255 | ~16 / ~19 |
| H_null | ~300 (incumbent 299.2) | ≥ 245 | ~300 (incumbent 278.1) | ≥ 245 | ~42 (incumbent 67.6 / 56.9) |

H_bal's centres are conditional on the observed D_k, so the evaluator computes them.

**Guards:**
- G1, not saturated: Q_k < 60 or D_k > 15.56.
- G2, not settled: |drift_k| > 25 AND the drift-extrapolated reading changes the verdict.

**Little check:** c_k = W_k·D_k/(Q_k − 22.66) must lie in [0.95, 1.30]. The E103L ref was 1.13 and W1 B2 was 1.076.

The incumbent itself predicts Q 299.2 / 278.1, W 67.6 / 56.9 and D 6.77 / 7.12 (forecast.json). Its implied c is 1.66, which is Little-inconsistent under every hypothesis.

### (6) Candidate under each outcome
There is at most one Round-7 candidate, `hospital_queue_dglevel`. It is inserted after mbenv and is active only at dg < 0.4 (byte-identical at dg ≥ 0.4). What it does:
- **queue:** queue ← min(queue, L relaxed downward with the W1-fitted tau);
- **wait:** wait ← wait·(Q_new − FL)/(Q_old − FL), if LITTLE_OK;
- **discharges:** untouched (mbenv's clip stays).

The fit is a deployment fit on W1 + W2 rows only, under G0: the gate is vacuous, because no data/runs row has dg < 0.4.

| Verdict | Candidate |
|---|---|
| **H_cap** | **Form A.** L(dg) = FL + (Q_REF − FL)·h(dg), with h piecewise linear through dg 0.10 (pooled W1 B2 + W2 S1), 0.25 (W2 S2) and 0.40 (h = 1). |
| **H_diag** | **Form B.** h(x), x = staffing·dg, through x 0.78 (W1 B2), 1.5 (W2 S1) and 3.13 (h = 1). W2 S2 (x 3.75) confirms h = 1 above. |
| **H_bal** | **Form C.** L = FL + max(0, a0 + elective − D_chain)/r(dg), with r through dg 0.10 (W1 B2 + W2 S1), 0.25 (W2 S2) and 0.40 (E103L ref), capped at 334.8. |
| **H_null**, UNRESOLVED, NOT_SETTLED, NOT_SATURATED, STOP, INVALID | **No candidate.** st2 stays and hospital_queue has no Round-7 A/B. |

With LITTLE_FAIL, the candidate is queue-only and its upside is roughly halved.

**The decisive evidence** is the sealed out-of-run prediction in item 5, made from W1 only (the market-st6 pattern). The evaluator reports each hypothesis's Q1/Q2 errors against its centre.

### (7) Expected public upside
The method is `work/w04_upside.py`:
- truth = the incumbent with the H law applied on the same 400 mimic schedules;
- candidate = the V law with a 7% level error;
- common baseline error N(0, 0.5σ);
- gain = mean s(cand) − s(inc).

Synthetic gain matrix (rows: candidate built under V; columns: truth H):

| V \ H | H_cap | H_diag | H_bal | H_null |
|---|---|---|---|---|
| Form A (cap) | **+0.0110** | +0.0069 | −0.0011 | −0.0116 |
| Form B (diag) | +0.0048 | **+0.0132** | −0.0048 | −0.0138 |
| Form C (bal) | +0.0012 | −0.0003 | **+0.0089** | −0.0095 |

**Exposure arithmetic.** 14.1% of steps are affected, the queue changes on 13-16%, and the per-step gain on affected steps is about 0.08 (all-obs mean). Together: about +0.011.

**Discount.** The synthetic assumes the law holds across all elective, urgent and overtime levels. I apply a realism factor of 0.5 (judgment, between the Round-5 public/S1 aggregate of 0.61 and hospital_queue's 0.14).

**Conditional on a clean verdict and a build:**
- central **+0.0055**;
- range **−0.004 to +0.013**;
- P(paired public gain ≥ +0.005) ≈ **0.45** (judgment).

**Unconditional:** P(a candidate verdict) ≈ 0.65 × P(built and A/B'd before freeze) 0.7 × 0.0055 ≈ **+0.0025**, and P(≥ +0.005) ≈ 0.2.

**Without W2.** A form-A build from W1 alone, taken over the same prior (cap 0.35 / diag 0.25 / bal 0.2 / null or other 0.2; judgment), has an expectation of about +0.003 (synthetic). It also carries no out-of-sample evidence, and it takes the full −0.012 loss if the effect does not generalise.

### (8) Probability the experiment resolves the ambiguity
From the selftest (`selftest/selftest_w2.json`; 300 noisy draws per hypothesis; nuisance parameters drawn uniformly: D at staffing 15 in 5.5-9.5, tau_Q 5-30, c 1.0-1.25, level uncertainty, AR(1) noise at W1 / E103L SDs):

| Truth | Verdict counts (of 300) | P(resolve) |
|---|---|---|
| H_cap | cap 291, bal 4, unresolved 5 | **0.97** |
| H_diag | diag 300 | **1.00** |
| H_bal | bal 291, cap 1, unresolved 8 | **0.97** |
| H_null | null 300 | **1.00** |

Robustness checks:
- **Noise ×2:** cap 0.99, diag 0.995, bal 0.945, null 1.00.
- **Start jitter:** 0.995, 1.00, 0.925, 1.00.
- **Wrong-candidate rate:** ≤ 1.3%.

**Misspecified worlds** (no clean hypothesis is true), out of 200 draws each:

| World | Result |
|---|---|
| half cap / half balance | cap 65, bal 57, unresolved 78 |
| half cap / half diag | cap 74, diag 8, unresolved 117 |
| slow relaxation (tau 40-60) | cap 183, unresolved 17 |

**Discount.** I set P(the world is close to one of the four forms) ≈ 0.6 (judgment: W1 has only 2.5 real points). For mixtures, about 45% get a nearest-form verdict that is partly right, and the rest go to UNRESOLVED, which builds nothing and loses nothing. So P(resolve, discounted) ≈ 0.6 × 0.985 + 0.4 × 0.45 ≈ **0.77**.

I report **0.70** to allow for dependence on elective, urgent or overtime, which the design holds fixed. That is a 29% haircut from the selftest's 0.985.

### (9) Can the candidate be built, gated and uploaded on Sunday?
Yes if prepared tonight. It is a narrow path.

**Tonight, at zero credits:**
- write `layer.py` with all three forms behind a form switch set mechanically from RESULT_W2's verdict;
- write the deployment-fit code (W1 + W2 rows);
- write the audit harness: reuse the Saturday s05 schedules; the layer is a min() cap, so it is bounded and cannot oscillate in long holds (the TCL lesson);
- write the PREREG template (form, windows, thresholds);
- rehearse end to end on `selftest/logs/valid_full.jsonl` and `fresh_reset_format_diag.jsonl`.

**Sunday:**

| Step | Time |
|---|---|
| W2 at about 08:00 | about 30 min |
| Evaluator | 1 min |
| PREREG seal | by about 09:30 |
| Fit and build | about 1 h |
| Gate (vacuous by construction; must show zero change at dg ≥ 0.4) | 10 min |
| W1/W2 in-sample checks, stress, late-horizon audit | about 1.5 h |
| Verifier | about 1.5 h |
| Production port | about 1 h |

Ready by about 15:00-16:00, which fits the 16:00-19:00 A/B.

**Risky:**
- a Round-7 unsupported-exposure rule copied from Saturday's F3 (a narrow W1 action box) would fail any dg < 0.4 law. The Round-7 PREREG must pre-register support on the (dg, staffing) plane covered by W1 + W2 (staffing 7.8-15, dg 0.10-0.25);
- the W1 rule-4 flag on mbenv's D bound stands (P3), and the layer does not touch D;
- form C depends on the chain's discharge forecast;
- verifier time.

P(exploit before the Sunday 20:00 freeze | resolved) ≈ **0.7** (judgment).

### (10) Credits remaining for hospital_queue afterwards
**0.**

A 100-credit variant (50 + 50 steps, windows = last 25 of each segment) would leave 20. I do not recommend it: H_bal's tau of about 10-15 and a possible slow drain (the W1 B1 tau was 27-50) need the longer windows. Unspent credits have no use after the Sunday 20:00 freeze.

## Interaction with the end-of-W1 state

W1 ended **settled** at dg 0.10: last-10 means Q 158.7, W 42.3, D 3.45. The probe reference at t1300 is Q 156.96, W 42.31.

**S1 keeps dg 0.10 and only moves staffing**, so:
- under H_cap there is no queue transient at all; S1 reads the level's staffing-invariance directly;
- H_diag needs a refill of about 30, which takes a few steps at inflow − D ≈ 9/step;
- H_bal needs a drain of about 37 with tau of about 10;
- H_null needs a refill of about 140 (at least 16 steps).

**Other transients:**
- Discharges have a ~10-step orientation lag after the staffing step-up (memo §3).
- Wait re-settles within about 20 steps, since the sojourn is (Q − FL)/D ≈ 136/7.
- Overtime stays 0, so there is no fatigue carry-over.

**S2 raises dg**, so every hypothesis moves the level up or leaves it. That avoids the slow-drain ambiguity of W1's B1, and it tests reversibility: a hysteresis world would fail the H_cap/H_diag Q2 bands and read UNRESOLVED.

**Fresh reset.** Releasing the guard is not needed: the design continues the guarded run. The evaluator still accepts a fresh-reset log with windows at segment t31-60 / t91-120 (the probe is skipped). The level windows are start-independent after the fill.

## Reconciliation with the sealed W1 wave-2 order

**What the order says.** W1's precedence (rule 8, R-2-8 / R-4-8) ordered "staffing-2.5 pinned hold [2.5, 0, 0.4, 0.6, 0, 1], about 80 steps, for a new-D Little point".

**Why this design replaces it:**
1. **It cannot deliver its purpose from the actual end-of-W1 state.**
   - The hold first has to refill about 150. At staffing 5, elective 0, the real rate was only +3.7/step (E103L t877-891), so the refill takes about 30-40 steps.
   - At staffing 2.5 the real D is about 1.0-1.5 (staffing-5 saturated D was 1.6-2.8; judgment), so the sojourn is about 190-290 steps.
   - With the W1-measured tau_W/sojourn of about 0.5-0.56, the wait tau is about 100-160 steps.
   - So after 80 (or even 120) steps the wait is less than about 30% of the way to its Little value. W1's own settledness rule (tau ≤ 60) would call it uninformative again.
   - The incumbent's forecast for that hold (work/w03) is D 3.5-3.8, the root's flat extrapolation below staffing 5, which is the F4 issue. It would mostly teach capacity-vs-staffing (a no-mbenv-v2 topic under R-2-4), not a Little point.
2. **This design still serves rule 8's stated need**, "a new-D Little point". It gives two settled Little points at a new D (about 6-8, staffing 15), with c_k sealed in L1. They are at higher D, not lower D.
3. **The W1 analysis itself** routes the dg halving to "a later (Round 7) pre-registered design" (analysis.json `wave2_note`). This is that design.

**Alternative (not sealed; the main session may choose it).** The rule-8 hold [2.5, 0, 0.4, 0.6, 0, 1] × 120:

| Item | Value |
|---|---|
| (1) Credits | 120 |
| (3) Mechanism | low-capacity settled wait: Little vs a wait ceiling of about 95 (max real wait 96) |
| (5) Prediction | under Little, W still rising through about 100-150 at t1420; under a ceiling, W at most 100 |
| (6) Candidate | no Sunday candidate: the point is unsettled, and a settled-wait layer needs D(staffing) below 5, which R-2-4 says not to build |
| (7) Upside | M_st exposure is 10.5% of test-like steps, but there is no buildable candidate |
| (8) P(resolve) | about 0.5 for "ceiling vs not", about 0.1 for a settled c |
| (9) Sunday feasibility | no |
| (10) Credits left | 0 |

This alternative is dominated.

## Things not asked
- hospital_queue r-drain / orientation (the Round-5 rdrain law scored +0.0023);
- fatigue or overtime spacing;
- returning case mix;
- elective or urgent dependence of the dg level (held fixed; a residual risk in item 8);
- staffing < 5 capacity (R-2-4: no capacity build).

## Process disclosure
Every computation was run through `shadow/run.sh`. The exceptions used the system python3 outside the wrapper:
- plain shell reads;
- several read-only JSON inspections (W1 RESULT / analysis, the Saturday RESULT / VERDICT, the W1 segment log, the design.json hash re-check);
- one scripted text substitution of the two sealed hashes into `evaluate_w2.py`.

None of them wrote outside this folder, touched a Production path, or used the network. I did not open any public receipt, ledger, leaderboard, recalibration file or best_known score. The incumbent's public score was used only as headroom context and chose nothing. Nothing was committed (the main session seals).
