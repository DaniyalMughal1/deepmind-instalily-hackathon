# W2-wildlife: a protected quota-5.5 hold (extension of E103L; planning only, zero credits spent)

| Field | Value |
|---|---|
| Mode | EXTENSION of the guarded long run `jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF` (E103L + W1), start_t = 1281. Do not release the guard. |
| Credits / cap | 70 / 70. That is all of the wildlife reserve, so 0 remain afterwards. |
| actions_sha256 | `84aae3f9cbbda4b4b59ebfdb63d06a5a80e38a956ce13211ed53c5d20796b83a` |
| forecast_sha256 | `623349717ac864a7e2094920fa5262f43432e459d1516a65b211c9ce02a0a478` (a rerun of forecast.py gives the same bytes) |
| evaluate_w2.py sha256 | `6c31d928268672ac9f3c21d985671ce9241596493d0502f8dceb4ef0bd017ae8` |
| design.json sha256 | `fc9ae8faac2681b2381b9ddb6fd54609d0e99172853f3ba9b3b08115d6cb942f` |
| selftest.json sha256 | `ed52cfa0255b74f856e27f248d042fdc8ecb359431c95c284eee98bc8aa17639` |
| Files | `w2lib.py` (schedule, SP law, analog entry), `forecast.py`, `make_design.py`, `evaluate_w2.py` (numpy only), `selftest.py`, and `work/` (e01-e10 exploration and value, cli_smoke) |

Nothing here read public scores, the ledger, the leaderboard or receipts. No git commands were run. The main session
seals the design.

## Why q = 5.5 and not 6.0: the knife-edge finding (zero credits)

The regrowth implied by the harvest identity is g(X) = dX + min(q, eX), with e taken from the R6 lane. On the h=1, c=0
crashes (W1 at q=8 and E103L t=787-801 at q=7), it peaks at about 6 per step: north 5.99 at X about 63, and south 5.72 at
X about 42 (`work/e03_surplus.py`, `e04_sp_fit.py`; the theta-logistic fit has an RMSE of 0.58-0.60 on 69 rows).

- At **q = 6 the sealed surplus-production (SP) law sits exactly on the saddle-node.** North would slide for hundreds of
  steps (71.5 at s=55, 61.7 at s=400), and south crashes only after about 100 steps.
- In 55 steps this "ghost" looks the same as a plateau.
- When truths are drawn from the SP law's own bootstrap, the evaluator's verdict matches the 400-step fate only
  **17.6%** of the time at q=6, against **86%** at q=5.5 (`selftest.json`, prior_weighted).
- At q=5.5 the SP law predicts a clean plateau: 80.0 north and 52.4 south (bootstrap 5-95%: 75-86 north, 10-60 south).
  It also differs from the incumbent's own hold forecast (st4 m = 92.9 / 75.6, `forecast.json`).

The R6 lane's recorded Round-7 idea ("a data point at quota ~6") is therefore met at 5.5, the value that can actually
be read in 70 credits. q=6.0 with the same 15+55 schedule is the alternative (below). It is not recommended.

## Proposed experiment: all ten items

**(1) Exact credits:** 70 (15 rest + 55 hold).

**(2) Exact intervention schedule** (the full list is in design.json `actions`):

| t | Steps | hunting_quota, habitat_protection, corridor_access | Role |
|---|---|---|---|
| 1281-1295 | 15 | (0, 1, 0) = exact r | Refill after the W1 p probe. The entry x0 is read at t=1295 |
| 1296-1350 | 55 | (5.5, 1, 0) | Sub-crash quota hold, hold step s = t - 1295 |

All values lie inside the bounds [0,8] x [0,1] x [0,1], which the design asserts.

**(3) Unresolved mechanism.** Below the crash quotas seen so far (8, 7 and 6.92), does a fully protected hold with the
corridor closed have a stable upper equilibrium (harvest = q below the maximum regrowth)? If so, at what level per
region? Or does it crash to the protected refuge (W1 levels: north 16-22, south 7-9)?

This is the R6 P7 dispute: the R6 law's quota branch settles at 31.9 in the south at q=6.5, against a band of [7, 20].
The gate cannot see it, because every regime row in data/runs is a crash at q >= 6.92. The R6 lane reckoned about half
of test-like regime rows have q in [5, 6.5] (s03). The q < 6.9 share is about 60% of regime rows.

**(4) Competing hypotheses** (design.json `hypotheses`):
- **H1 SP plateau:** the sealed SP law is right.
- **H2 other plateau:** a plateau exists, but at a different level. The incumbent's view falls in this class.
- **H3 crash:** the refuge is independent of q, or sustained regrowth is well below 5.5.
- **H4 ghost:** maximum regrowth lies 0.05-0.3 below 5.5, so a slow bottleneck ends in a late crash.
- **H5 no response:** prey stay near K.
- **H6 split:** north plateau, south crash. South maximum regrowth is 5.72, and the bootstrap gives
  P(south gmax < 5.5) = 0.15.

**(5) Sealed predictions** (metric window s=46..55 = t=1341..1350; slope over s=36..55; exponential fit over s=16..55;
entry predicted at N 123-141 and S 101-112 from 5 real r analogs):

| Hypothesis | North m | South m | Signature | Verdict |
|---|---|---|---|---|
| H1 | 81.0 [77.1, 86.1] | 53.7 [47.5, 60.1] | PLATEAU, b about -0.08 / -0.11, \|d_SP\| <= W (7 / 8) | V_SP |
| H2 | [45, 103) outside m_SP +- W (st4: 92.9, d_SP +12.2) | [30, 82) outside +- W (st4: 75.6, d_SP +21.7) | PLATEAU, off-band | V_PLATEAU_OFF |
| H3 | <= 35, or A <= 35 (A about 14-28) | <= 20, or A <= 20 (A about 7-14) | CRASH | V_CRASH |
| H4 | about 67-72, A 58-69 | about 44-50, A 36-47 | Looks like an off-band plateau | V_PLATEAU_OFF, AMBIGUOUS or CRASH accepted; V_SP is an error |
| H5 | >= 103.0 | >= 82.3 | NO_RESPONSE | V_WEAK_RESPONSE |
| H6 | as H1 | as H3 | split | V_SPLIT |

The sealed R6 law, run from the same entry, gives m = 77.7-79.6 / 50.4-50.8. That is inside the SP band, so this design
cannot separate the R6 law from the SP law at q=5.5. It says so here and does not claim otherwise.

**(6) Candidate under each outcome** (at most one wildlife candidate: `wildlife_sphold`, prey only, on regime rows
q >= 5 and h >= 0.9; the st4 chain stays frozen everywhere else). Amended after review (see "Review response"):
- **V_SP:** the SP law per region, X' = max(7, X + rX(1-(X/K)^theta) - min(q, eX) - k_c c X).
  - r and theta are **frozen at the sealed pre-W2 values** (forecast.json `sp.params` and `round7_deploy.V_SP`), fitted
    on W1 t=1158-1211 and E103L t=787-801 only. W2 is never fitted under V_SP, so it stays the out-of-run evidence for
    q < 6.9, as the st6 settled-level test was for market.
  - k_c is a corridor loss fitted G0 on data/runs E103L t=877-983. This fixes the R6 P5 onset gap and is visible to the
    gate.
  - **Coverage:** every q >= 5 except a knife-edge band |q - gmax_sealed| < 0.2 (north 5.80-6.20, south 5.50-5.90),
    where the incumbent is kept. Below the band this is the SP plateau branch; above it, the SP crash dynamics,
    including q in [gmax + 0.2, 6.9).
- **V_PLATEAU_OFF:** the same layer, but r and theta are refitted including W2. The q < 6.9 part is then in-sample
  (disclosed, and discounted by the verifier). Same coverage rule with the refit gmax, so under H4 the band moves down
  with the refit gmax.
- **V_CRASH:** a refuge crash law for every q >= 5, with the R6 crash branch and no quota branch. The onset time
  constant is interpolated in q between the q=8 and q=5.5 fits.
- **V_SPLIT:** per-region branches: the V_SP rule (frozen, with the band) in the plateau region, and the refuge crash
  law for every q >= 5 in the crash region.
- **V_WEAK_RESPONSE or V_AMBIGUOUS:** no q < 6.9 build. Round 7 gets at most a crash layer restricted to q >= 6.9, and
  only if its pre-gate central gain is at least +0.003. On e09 that gain is +0.0019 under SP truth, so in practice
  st4 stays.

**(7) Expected public upside** (`work/e09_coverage.py`, `work/e10_value.py`; restated after review):
- **Method.** 120 test-like category_mimic schedules (seeds 11-13, 4,000 steps each), run through the st4 runtime.
  Each truth scenario replaces the prey truth on regime rows. On covered rows the candidate prey score is 0.84 (the R6
  out-of-run level). The gain is the sum of (0.84 - st4 score) / 4 over covered rows, divided by all rows.
- **Exposure is lumpy.** Regime rows per 0.25-wide q bin, from q = 5.0 up: 1090, 1387, **0**, 863, 1174, 471,
  **2299**, 147, 2469, 352, 210, 1446. Of the 4,807 regime rows at q 5.5-6.75, 2,299 fall in the single 6.5-6.75 bin, and the
  bin holding q = 5.5-5.75 itself is empty. The schedule-level bootstrap (2,000 resamples) below covers this sampling
  variance.
- **Incumbent score on regime rows against SP truth,** by bin from q = 5.0: north 0.78, 0.81, -, 0.64, 0.60, 0.44,
  0.41, 0.46 (then 0.38-0.56 at q >= 7); south 0.82, 0.80, -, 0.51, 0.45, 0.41, 0.40, 0.42. The **plateau branch that
  W2 tests directly (q <= 5.8 N / 5.5 S) is where st4 already scores about 0.8.** The value sits in the SP crash
  branch just below 6.9, which W2 validates only through the shared g curve.

S1-style gains by verdict and coverage:

| Truth / verdict | q >= 6.9 only (no W2) | Pre-review sealed guard | Amended candidate | W2 increment (boot 5-50-95) | Candidate boot 5-50-95 | P(candidate >= 0.005), sampling only |
|---|---|---|---|---|---|---|
| SP / V_SP | +0.0019 | +0.0020 | **+0.0035** | +0.0016 (0.0005, 0.0015, 0.0032) | 0.0017, 0.0034, 0.0057 | 0.12 |
| CRASH (gmax x0.8) / V_CRASH | +0.0021 | - | **+0.0055** | +0.0034 (0.0016, 0.0032, 0.0055) | 0.0032, 0.0054, 0.0081 | 0.61 |
| SPLIT (south x0.8) / V_SPLIT | +0.0020 | - | **+0.0044** | +0.0024 (0.0010, 0.0023, 0.0041) | 0.0023, 0.0042, 0.0066 | 0.30 |

- The pre-review mapping added only **+0.0001** over the q >= 6.9 layer under V_SP, which confirms the reviewer's r03.
  The amended coverage raises that to +0.0016.
- **Expected value (`e10_value.json`).** The verdict priors are judgment: V_SP 0.40, V_PLATEAU_OFF 0.20 (half value),
  V_CRASH 0.10, V_SPLIT 0.10, V_WEAK/AMBIGUOUS 0.20. These are cut from the bootstrap's roughly 0.86 plateau share
  because of the reviewer's out-of-sample misses (below). With a public/S1 ratio of 0.8 (judgment):
  - E[W2 increment] = +0.0014 S1, or about **+0.0011 public**.
  - Multiplied by P(exploit) 0.45, that is about **+0.0005**.
- **Candidate, given that one is built.** Central about **+0.0028 public**, range -0.004 to +0.008 (judgment; the low
  end is a false V_SP on a slow-drift truth). P(paired public gain >= +0.005) is about **0.18**; that figure is from
  sampling only and does not include the public/S1 ratio.
- **Without W2:** the zero-credit q >= 6.9 layer is about +0.0019 S1. That is below this design's own +0.003 build
  threshold and well below the +0.005 promotion bar, so SKIP most likely means no wildlife candidate in Round 7.
- **Ranking note.** This is a low-value experiment. Credits cannot be transferred, so the real cost is 5-7 Sunday build
  hours. Rank wildlife near the bottom of the Wave-2 list. SKIP is a close alternative.

**(8) Probability the experiment resolves the ambiguity:**
- **Selftest, 250 draws per hypothesis, rerun after the fixes:**
  - 0.5% noise: H1 1.00, H2 0.99, H3 0.95, H4 1.00 (acceptable set), H5 1.00, H6 1.00.
  - Stress (1% noise plus AR(1)): 0.94-1.00.
  - False V_SP: at most 0.008.
  - Prior-weighted fate match: **0.86**.
- **Malformed logs:** truncated, NaN, duplicate, wrong actions, no header, **header without actions**, and a reset
  state indexed either **t=1281..** or t=1.. all return INVALID. A log re-indexed to t=1..70 gives the same verdict.
- **Discounted to about 0.60 (judgment, the reviewer's figure, adopted).** The reviewer's third-hypothesis stress
  (`review/r04_checks.json`):
  - A slow linear drift of -0.1 per step on top of the SP level reads V_SP in 200/200 draws. That is a false
    confirmation that 55 steps cannot rule out: the power_grid_tcl failure mode.
  - A damped oscillation gives V_AMBIGUOUS in 89/200.
  - A slow approach to the SP level (tau 30-45) gives V_PLATEAU_OFF in 200/200.
  - Add to this the SP form's out-of-sample misses listed under Risks.

**(9) Sunday feasibility:**
- **Build.** The `wildlife_sphold` lane is about 5-7 h, reusing R6 s04-s08 (deploy fit, gate, W1/W2 checks, stress,
  late-horizon audit, parity). Freezing r and theta under V_SP removes one refit step.
- **Timeline.** Data at about 08:30 puts the PREREG at about 10:00, gate and checks at about 14:00-15:00, and the public
  A/B at 16:00-19:00, but only if everything passes first time.
- **Tonight, at zero credits:** the layer.py skeleton (SP law, corridor term, band rule, apply/fit sides), the k_c fit
  on 877-983, and a PREREG template with every verdict branch pre-written.
- **Risks.**
  - The late-horizon audit in holds longer than 300 steps near q 5.9-6.9: the SP crash branch there is extrapolated.
  - The R6 lane failed two of its own kill criteria.
  - The verifier discounts V_PLATEAU_OFF.
- **P(built and gated by Sun 20:00 | resolved)** is about **0.45** (judgment, the reviewer's figure, adopted).

**(10) Credits remaining for wildlife afterwards:** 0.

## Interaction with the end-of-W1 state

- **State at t=1280.** W1 ended mid-way through the 7-step exact-p probe: prey 49.2 / 35.1, falling about 7 per step,
  corridor open, predators 2.00 / 1.95. Holding q=5.5 straight away from there would start the hold at the SP law's own
  unstable threshold; for north, the R6 law's threshold at q=6 is 48.2. A fall would then be uninterpretable.
- **The rest.** The 15 r steps close the corridor (the in-transit pool returns with an e-fold of 7-9, so about 2
  e-folds) and refill prey to about K. The analog prediction for t=1295 is N 123-141 and S 101-112. A small overshoot is
  possible: the probe never pushed prey below 30, so W1 HA5 predicts at most +0.10.
- **Conditioning on the observed entry.** The evaluator conditions on the observed x0 at t=1295, so an entry off the
  prediction does not bias the verdict. The selftest draws x0 over the analog band +-5.
- **Predators** stay at about 2.1, matched to W1's q=8 crash. That makes W2 the q=5.5 twin of W1 in h, c and predator
  state; only q and the entry differ.
- **Continuity check.** The first row (t=1281) must have both predators in [1.5, 3.0] and |prey - prey(1280)| <= 25.
  Otherwise stop, and do not release the guard.
- **No fresh reset.** A reset reads predators of 8-15, which is not the late-run state that 75% of scored steps sit in.

## Reconciliation with the sealed W1 wave-2 orders

- **W1 wave-2 list.** W1 analysis.json `resolved.wave2` is empty: no sealed W1 consequence requests credits. The one
  wave-2 order in the W1 rules (DR1 AMBIGUOUS: continue (8,1,0) for up to 70 steps) did not fire, because DR1 returned
  SPLIT.
- **DR4.** DR4 was inconclusive, with "no funded follow-up" (a clean repeat needs 107 or more credits), so it is not
  revisited.
- **Deferred Shadow builds.** R17 deferred the DR5 food-bank law and the DR7 predator coupling to Shadow builds, which
  cost no credits. W2 neither needs nor blocks them. W2 predators during a q=5.5 hold (prey 50-80) are reported as
  information only.
- **DR3.** The DR3 H re-gate (Shadow) is independent of W2.
- **R6 addendum.** The R6 lane's ADDENDUM A4 left the onset/quota-branch changes for a pre-registered wave-2 design.
  This is that design. The corridor-onset part needs no credits: it is fitted on data/runs 877-983 and pre-registered
  in the Round-7 PREREG.

## Risks (disclosed)

- **The SP law is unvalidated out of sample, and both independent checks go against it** (review r05).
  - On E101B t=31-55 (q=7, h=1, c=0, not in the fit), SP gives 63.7 N / 39.3 S at s=24 against 45.8 / 25.3 observed.
    Predators there are 3.2-4.6, about 2x late-run, which may explain the gap; that is unverified.
  - On 1038-1055 (q=4.32, h=0.96), SP predicts a flat level of about 15, but prey rose to 32 N / 23 S. Low-X regrowth
    or the exposure e is therefore misspecified. Refuge levels in the crash branch carry this error.
- **The value sits outside the tested point.**
  - W2 tests the plateau branch at q=5.5. The candidate's value comes mostly from the SP crash branch at
    q in [gmax + 0.2, 6.9), which W2 validates only through the shared g curve.
  - The R6 P7 dispute (the south level at q=6.5) is **not** observed directly. At q=5.5 the R6 law and the SP law cannot
    be told apart (m 77.7-79.6 / 50.4-50.8, inside the SP band).
  - The knife-edge band is ±0.2 around the point gmax, narrower than the bootstrap gmax 5-95% (N 5.79-6.28,
    S 5.39-6.09). If the north gmax is in the upper tail, the crash branch at q 6.2-6.3 would be wrong.
- **Corridor.**
  - Only about 4% of test-like regime rows have corridor near 0 (review r03 `frac_c0_regime`), while W2 measures c=0
    only.
  - The interaction between q < 6.9 and the corridor rests on the additive k_c term, which is fitted at q=6.92 on
    877-983.
- **Hold length.** 55 steps say little about holds longer than 300 steps (48-81% of regime rows). A slow-drift truth
  would read as V_SP (see (8)).
- **Upside.** The upside is small and the exposure is lumpy: the bootstrap 5-95% for the V_SP candidate is +0.0017 to
  +0.0057.
- **Credits and fallback.** The design uses all 70 wildlife credits, leaving no reserve. If the extension is refused,
  nothing is sent: there is deliberately no reset fallback.

## Review response (review verdict "fix")

- **Blocking 1: the upside ignored the guard. Adopted option (a).**
  - V_SP, V_PLATEAU_OFF and the plateau region of V_SPLIT now cover every q >= 5 except |q - gmax| < 0.2. That
    includes [gmax + 0.2, 6.9) with the SP crash dynamics.
  - e09 reproduces the reviewer's number under the old mapping: +0.0001 over the q >= 6.9 layer. Under the amended
    mapping the W2 increment is +0.0016 (V_SP), +0.0034 (V_CRASH) and +0.0024 (V_SPLIT). The prior-weighted expectation
    is about +0.0011 public, or about +0.0005 after P(exploit) 0.45. Upside, P(>= +0.005) and (7) are restated.
  - I agree with the reviewer's ranking consequence: wildlife belongs at or near the bottom of the Wave-2 ranking.
  - I kept RUN rather than SKIP for three reasons:
    - the user named wildlife below 6.9 as a priority question;
    - the credits cannot be transferred;
    - without W2 the zero-credit q >= 6.9 layer (+0.0019 S1) fails both the +0.003 build threshold and the +0.005 bar,
      so SKIP most likely yields nothing.
  - The main session may still choose SKIP to free the Sunday build hours. The SKIP rationale is in "Alternatives".
- **Blocking 2: W2 in-sample under V_SP. Fixed.** Under V_SP, r and theta are frozen at the sealed pre-W2 values
  (forecast.json `round7_deploy.V_SP.params_frozen_pre_W2`, `refit_with_W2: false`). Only V_PLATEAU_OFF refits with W2,
  disclosed as in-sample. DR1 text, `evaluate_w2.VERDICT_CONSEQUENCE` and all shas are regenerated.
- **Minor issues.**
  - A header without `actions` is now INVALID in extension mode.
  - The continuity test now also runs on t=1281-indexed logs. Both cases were added to the selftest and return INVALID.
  - Per-bin counts and a schedule bootstrap are reported in (7).
  - The E101B and 1038-1055 misfits, the 4% corridor share, and the third-hypothesis stress results are disclosed in
    Risks and (8).
  - P(resolve) is lowered to 0.60 and P(exploit) to 0.45.
- **Unchanged.** The schedule and actions_sha256 (`84aae3f9...`) did not change.

## Alternatives considered (not sealed)

- **Hold at q=6.0 with the same 15+55:**
  - (1) 70 credits.
  - (2) r x15, then (6, 1, 0) x55.
  - (3)-(4) same question, but at the SP saddle-node.
  - (5) The SP law gives m about 72 north and 44 south, still sliding.
  - (8) Prior-weighted fate match is **0.176**, so the verdict mostly cannot tell a plateau from a late crash.
  - Rejected.
- **No rest, q=5.5 for 70 steps from 49/35:** the hold would start at the unstable threshold, so the result would not
  tell bistability from a crash. Rejected.
- **SKIP (0 credits):** Round 7 at most gets a q >= 6.9-only crash layer (+0.0019 S1 under SP truth, below the +0.003
  build threshold). It stays viable, and close in expected value (about -0.0005), if the main session prefers to spend
  no Sunday build hours on wildlife.

## Reproduce

```
cd <shadow-lab>
bash shadow/run.sh reserve/wave2/wildlife/forecast.py      # forecast.json, sha 623349717... (deterministic)
bash shadow/run.sh reserve/wave2/wildlife/selftest.py      # selftest.json (fixed seeds; about 35 s)
bash shadow/run.sh reserve/wave2/wildlife/make_design.py   # design.json (asserts both shas)
bash shadow/run.sh reserve/wave2/wildlife/evaluate_w2.py --log data/reserve/wildlife/jW04nJW8AuvTDmWbWRZeZXB_Z_VBDiAF.W2-wildlife.jsonl --out reserve/wave2/wildlife/RESULT_W2.json
```
