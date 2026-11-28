# Ground Truth · Plan to win the numerical competition

# Pre-execution audit: Wed Sep 23, 20:40 Toronto (read-only; 0 credits, 0 uploads, 0 code changes)

## A. Current-source check

| Source | Checked | How |
|---|---|---|
| Portal: challenge | **YES** | Re-read live; alphanumeric sentence diff vs PROMPT.md. The only residue is formatting (link text, code fences, list numbers). |
| Portal: systems (briefs) | **YES** | Live page vs `kit/briefs.md`: 0 kit prose fragments missing from the portal. The only extra portal lines are page chrome. |
| Portal: guide | **YES** | Diff vs README.md: formatting-only residue. |
| Portal: FAQ | **YES** | Diff vs FAQ.md: formatting-only residue. |
| Current participant kit | **YES** | `~/Downloads/toronto26-participant-kit` is byte-identical to the repo's `kit/` (all 10 files). |
| All 10 briefs | **YES** | Observables, controls and bounds on the portal = kit = `static/kit_meta.json` (0 mismatches). |
| All 10 mechanism/init sections | **YES (text)** | The collapsed sections are verbatim in the kit, plus the "Shared observation & reset rules" paragraph. |
| All 10 r/p actions | **YES** | The exact JSON of every r and p appears on the portal and matches the parsed metadata. |
| All 10 static documents | **NO** | No credentials yet: no `~/.groundtruth.env`, nothing in the environment. `documents()` has not been read. |

## B. Plan verdict: **PLAN VALID WITH MINOR CORRECTIONS**

**Rules and interfaces.** No official rule contradicts any plan assumption. Every fact in items 3–15 of your checklist matches the live portal and kit:
- 10 systems; exactly 2 of 3 mechanisms active;
- same parameters and mechanisms across participants and phases;
- the reset/randomization wording;
- 2,000 steps per system, no daily reset; waiting, preparation and recovery all cost; reset, brief, documents and budget are free;
- the ZIP layout and limits;
- the `predict` contract and the 7 context keys;
- Python 3.12 / numpy 2.3.5 / scipy 1.16.3 / sklearn 1.7.2 / joblib 1.5.2 / 2 CPU / 3 GiB / 1,200 s per folder process;
- four categories at 25% each;
- the scoring formula; ten-system mean; missing, crashed or timed-out = 0;
- 3 slots per system per Toronto day, shared, all-or-nothing, latest counts;
- public opened Sep 23 09:00, then 23:30 sweeps; final window Sep 28 12:00 to Sep 30 12:00, hidden until close;
- Gemma is optional, separate key, earns no points.

**Starter probe.** Skipping it is allowed: the guide says "run them once you are ready… change your research design as you learn". Nothing requires it. Its 16-step uniform-random blocks are dominated by our power_grid pilot.

**The corrections are only these:**
- timing;
- two tooling gaps in the harness (fix before Sunday's RC1 check);
- recording the S1 upload.

## C. Differences found

| Existing assumption | Current official fact / observed state | Impact | Minimum correction |
|---|---|---|---|
| Day-1 schedule starts ~13:00 with credentials in hand | It is 20:40; no credentials yet; no documents read | Tonight's pilot block may not fit safely | Timing change in §E. Order unchanged. |
| S1 persistence upload happened ~15:30 | `subs/ledger.jsonl` has only a `built` event, no `uploaded` | Unknown whether a slot was used today; the determinism test hasn't run | Upload tonight (or record it if already done). The determinism re-upload moves to *tonight*, straight after S1: identical bytes need no scored result first. |
| Harness `--docker` approximates the sandbox | `docker run --network none … pip install …` cannot install the pinned wheels without network | The optional Docker mode would fail. The default `uv` pinned mode is correct and unaffected. | Before Sunday: build a pinned image once (with network), then run it `--network none --cpus 2 --memory 3g`. |
| Harness context = placeholder `brief`/`documents` | Official context carries the real public brief and documents (`{id,title,text}`) | None today (T3 ignores context). Later models must not assume a context shape. | After `fetch-static`, the harness passes the real `static/<sys>/brief.json` and `documents.json`. |
| Builder excludes dot-dirs and junk | Rules forbid virtual environments in the ZIP | A non-dot `venv/` inside a `--source` folder would be packed | Add `venv` / `site-packages` to `JUNK_NAMES` (one line, before the first model ZIP on Thu). |
| The three candidate mechanisms "per brief" | Only traffic, supply_chain and hospital_queue *name* "three possible mechanisms; exactly two apply". The other 7 are inferred from brief wording. | Already labelled "inferred" in §8; unverified until the documents are read | Read all 10 documents before generating Thursday's contrast specs. |

**Items confirmed with no change:**
- gw.py endpoints and payloads (`/reset {system_id}`, `/step {run_id, intervention}`, `/budget|brief|documents/<id>`, Bearer auth, Idempotency-Key, same-key retries) match `kit/client.py` and `collect.py`. It reads `simulator_steps_remaining`, falling back to `remaining`.
- make.py produces root-level exact-ID folders and enforces 30/300 MiB, the per-system slot check (all-or-nothing) and the public-verified-before-final rule.
- ledger counts shared slots per Toronto date.
- Keys live only in `~/.groundtruth.env` (outside the repo; `*.env` is gitignored), and make.py scans for secrets.
- Every compatibility command pins Python 3.12 (the `.venv` and `uv --python 3.12`).

**Still unverified until tonight's free and ≤2-credit checks:**
- whether run replacement is per system or global;
- reset-key replay;
- reuse of a step key with a different payload;
- which observables are randomized at reset, per system;
- the maximum run length (none stated; long runs run in one sitting, and the WAL keeps data if a run is cut).

**Plan components, one line each:**
- **CONFIRMED:** 1 gateway (endpoints); 3 census; 4 pilot; 5 G1; 6 contrasts; 8 recovery ladder; 9 OAT; 10 APRBS; 11 credit templates; 12 L2; 13 L1; 15 rollout validation; 16 public A/B; 17 fallback; 18 ZIP builder (plus the one-line `venv` exclusion); 21 final process; 22 Gemma.
- **UNVERIFIED:** 1 gateway (the three behaviors above); 2 reset behavior; 14 initial-state handling (per system, until census and twin); 7 long run (max run length); 23 per-system hypotheses (documents unread).
- **MINOR CORRECTION:** 19 harness (Docker mode, real context); 20 daily schedule and 24 Wed→Thu timing (§E).

**Other checks:**
- **Recovery (C).** KNOWN TEST STRUCTURE: recovery pulse *levels* are 70–100% of r→p per control, and "repeated stress… different recovery intervals". Everything else (durations, gaps, counts, rest level, other categories' actions) is OUR RESEARCH DESIGN. The plan already separates the two.
- **Slots (D).**
  - Mon: S1 public ≤10:30 (optional), S2 FINAL RC1 (10 systems), S3 held until the receipt is verified.
  - Tue: S1 and S2 public RC2, S3 FINAL.
  - Wed: 3 fresh slots, corrections only.
  - Never more than 3 per system per day. One final always lands Mon, with a correction path on both Tue and Wed.
- **Runtime (E).** 1,200 s per independently evaluated folder process, covering loading plus all 40 episodes. The harness runs one fresh process per folder. The local budget is 150 s, so the margin is 8×.
- **Whole schedule (F).** Legitimately used only by L2's causal whole-episode filtering. Category routing stays stretch-only.
- **Harness extras (item 16).** 40×4,000 episodes; NaN, huge and ±edge initials; n=1 and n=5,000; integer actions; extra action keys; determinism; leakage; mutation; the broken-forecaster negatives. None contradicts the contract, and all are strictly stronger than it. **Keep them all.**

## D. Ten-system schema verification

"Reset text ✓" means the wording is verified verbatim. The *empirical* randomized set is pending the census.

| System | Observables | Controls | Bounds | Reset text | r/p | Docs read |
|---|---|---|---|---|---|---|
| epidemic | daily_cases, hospital_load | school_closure, mask_mandate, vaccination_rate | ✓ | ✓ | ✓ | ✗ |
| market | price, volume, depth | interest_rate, transaction_tax | ✓ | ✓ | ✓ | ✗ |
| traffic | flow_a, flow_b, speed_a, speed_b | signal_timing, lane_closure, toll, ramp_metering, freight_priority, clearance_effort | ✓ | ✓ | ✓ | ✗ |
| power_grid | load, frequency, renewable_share | price_signal, reserve_dispatch, charging_allowance, interconnector | ✓ | ✓ | ✓ | ✗ |
| supply_chain | shipments, inventory_supplier, inventory_retail | order_quantity, lead_time_buy, product_mix, production_effort, receiving_effort, maintenance | ✓ | ✓ | ✓ | ✗ |
| wildlife | prey_north, predator_north, prey_south, predator_south | hunting_quota, habitat_protection, corridor_access | ✓ | ✓ (global rule only) | ✓ | ✗ |
| reservoir | level, inflow, outflow, quality | release_rate, irrigation_allocation, withdrawal_depth, aeration | ✓ | ✓ | ✓ | ✗ |
| ad_auction | win_rate, spend, conversions | bid, budget_cap, targeting_breadth | ✓ | ✓ | ✓ | ✗ |
| social_contagion | adopters_a, adopters_b | seeding, incentive, bridge_outreach | ✓ | ✓ | ✓ | ✗ |
| hospital_queue | wait_time, queue, discharges | staffing, elective_scheduling, diagnostic_allocation, urgent_priority, overtime, followup_capacity | ✓ | ✓ | ✓ | ✗ |

## E. Tonight's timing correction (same order, nothing rushed)

**Realistic tonight (about 1.5–2 h once credentials exist):**
1. Credentials → `~/.groundtruth.env`.
2. **S1**: upload the persistence ZIP for all 10. **Straight after, the determinism re-upload of the same bytes for one system.** Record both in the ledger. Both must be in before ~23:15.
3. Free calls: `gw.py status` and `fetch-static` (briefs and documents saved).
4. `api_test.py` (≤2 credits).
5. Census (free).
6. Claude reads all 10 documents into `notes.md`.

**Pilots (~3,080 credits)** run tonight **only if** all of the following hold:
- the API test shows per-system replacement and no double-charging;
- the documents contain nothing that changes r/p or the pilot shape;
- at least 45 minutes remain before you stop.

Otherwise they run **Thu 09:00** as the first block. The run is automated, and its fixed-length cap is the same whether it happens tonight or Thursday. Thursday then compresses to: pilots → G1 → contrasts → long runs (evening), with L2 v0 built in parallel.

## F. Next actions (from the approved plan)
1. **You:** create `~/.groundtruth.env`. Upload `subs/zips/PUBLIC_0923_1253_9b883d70.zip` (public, all 10) and then the same ZIP again for **one** system (determinism test). Record both uploads with `src/ledger.py uploaded …`.
2. `.venv/bin/python src/gw.py status && .venv/bin/python src/gw.py fetch-static` (free), then read all 10 documents.
3. `.venv/bin/python src/api_test.py market ad_auction` (≤2 credits). Stop on either WARNING.
4. `.venv/bin/python src/census.py run --n 60 && .venv/bin/python src/census.py analyze` (free).
5. Pilots: `src/run_pilots.py --systems market`, then the rest. Tonight if the §E gates pass, otherwise Thu 09:00.

---

## 0. Context

We are entering the Instalily × Google DeepMind Toronto 26 forecasting challenge, an individual competition.
There are ten black-box simulators with 2,000 paid steps each. Each system is scored on 40 × 4,000-step open-loop forecasts.
The goal is the highest **final private** score, which is the mean of the ten per-system scores.
Today is Wed Sep 23, ~13:00 Toronto time. We have spent 0 credits and uploaded nothing. Time available is part-time, 4–6 h/day, with Claude Code.

**Sources read**
- The 29-page problem PDF.
- The portal pages: challenge, briefs, guide, FAQ.
- The participant kit, downloaded to the scratchpad: `PROMPT.md`, `briefs.md`, `client.py`, `collect.py`, `fit.py`, `example_submission/predict.py`, `FAQ.md`, `README.md`.

**Not yet read:** `sim.documents(system)` (needs the gateway key). It is Day-1 step 3 and may change §8.

**Process.**
- 8 independent read-only analyses: 5 system analysts covering 2 systems each, plus critics for experimental design, modeling and operations.
- 3 adversarial reviewers on the draft: a rules fact-check, an execution-realism check, and a math/technical check.
- Their corrections are adopted. The most important: run sequencing, idempotency-key design, scope cut to fit ~30 part-time hours, and the stability and validation math.

**Environment check.** `uv`, Python 3.12, Docker and git are installed (10 cores, 24 GB). The default `python3` is **3.14**, so every runtime and harness command must pin 3.12.

### Facts from the rules that change the strategy

| # | Fact (source) | Consequence |
|---|---|---|
| F1 | "Reset returns the hidden state to its fixed public initialization convention and **randomizes only the listed observable initial quantities**." Unobserved quantities follow "a fixed deterministic initialization rule". "There is no random prehistory." (PROMPT.md, briefs.md). PDF p.3: "Readings are true values plus **small measurement error**. The systems are **not random**; scoring uses the true values." | Each system is a deterministic map from (initial observables, u₁..u₄₀₀₀) to y₁..y₄₀₀₀. Hypothesis: the hidden state is g(true y0). The briefs say "observed/reported" totals, so g(noisy y0) is possible; compare both in CV. Your idea I is half right: true initial observables *vary per episode*, so we condition on `initial` and shrink only where the data justifies it. |
| F2 | Each brief gives a **reference recovery action r** and a **pulse action p**: "Recovery scenarios use 70–100% of the distance from recovery to this action, independently per control." | The recovery category (25%) has known pulse **levels**: r+λ⊙(p−r), λᵢ∈[0.7,1]. Durations, gaps, counts and rest levels are **not** given. The other categories are *probably* anchored on r/p but may use any in-bound action. The briefs' "Compare X vs Y" sentences are research suggestions: likely informative, not a guaranteed test design. |
| F3 | Reset conventions. Fixed hidden state: traffic ("roads and crossings start empty"), ad auction ("initial reports are the only random initial state"), power grid ("same asynchronous population at reference price 0.8"), market ("warehouses start half full…, dealer books start neutral"). Hidden state set by y0: hospital ("fixed function of the reported initial count"), epidemic ("age mix determined by the observed initial cases"), supply chain ("stocks split into fixed class shares"). Reservoir: "internal layers start from the same reference profile"; wildlife follows the global rule. | **The value of y0 is system-specific.** For traffic, ad auction, market and the power grid, `initial` is *probably* irrelevant, and same-action runs from reset should be exact replicates up to noise (verify). For integrator and compartment systems, y0 sets the hidden state and may be remembered for a long time. |
| F4 | Reset is free. A reset **starts a new run that replaces the old one**; whether per system or per participant is *unverified*. `step` retries reuse an Idempotency-Key. Out-of-bounds steps are refused for free. | **Reset census:** free initial observations. **Re-rolling:** pick y0 for free. **Run sequencing is a hard constraint:** a stray reset kills a live run, so long runs are executed in *one sitting* and `gw.py` refuses resets while a long run is open. Idempotency keys must include the server `run_id`; resets always get fresh keys. |
| F5 | 2,000 steps per system vs 4,000-step test episodes. | Share of scored steps by time since reset: t≤100 2.5%, 101–400 7.5%, 401–1000 15%, 1001–2000 25%, **2001–4000 50%**. Accumulated hidden state (slow modes, stocks, stress memory) dominates. Order, recovery and composition (75%) keep switching actions, so **transients after switches recur at every horizon**. Only the reset transient is minor. |
| F6 | Reservoir: "seasonal river supply", "a tick is one operating day". Power grid: reference price 0.8 before t=0. | Possible exogenous clock (prior period 365; the census decides whether the phase is fixed at reset) and a known virtual prehistory. Check every system with a residual periodogram against t. |
| F7 | Only **final** standings rank. Public receipts show per-system scores; final receipts show acceptance only. A crash scores 0 and still burns the slot. The latest accepted upload counts. Final window: Mon 28 12:00 to Wed 30 12:00. The 3 slots per system per day are shared with public. | Public slots are the **only 4,000-step oracle**, free to use Wed–Sun. Only upload to final a folder **byte-identical** to one that already scored *as expected* in public. |
| F8 | Runtime: numpy 2.3.5, scipy 1.16.3, scikit-learn 1.7.2, joblib 1.5.2; 2 CPU, 3 GiB, 1,200 s per system folder. Acceptance needs: a readable ZIP ≤30 MiB (≤300 MiB expanded); root folders named exactly by system ID, each with `predict.py`; and a free slot for **every** included system (all-or-nothing). Import errors are accepted, then score 0. | Speed is a non-issue for sane models. The real traps are import and version errors, pickles, silent fallbacks, and multi-system ZIPs declined because one system has no slot left. The kit starter raises on a `context['family']` string mismatch (unverified equality), so gate on the observable set instead. |
| F9 | `context['documents']` = public static documents, identical at scoring. | Free priors, currently unread. |

## 1. Competition analysis: what actually decides the ranking

1. **Breadth dominates.** Rank = mean of ten per-system scores, and zeros stay in the denominator. Moving a system from 0 to 0.5 is worth 5× more than moving another from 0.80 to 0.90.
2. **Within a system, accumulated state decides the score.** In order of impact:
   - wrong equilibria;
   - wrong slow drift or accumulation (fatigue, depletion, wear, immunity, learned routes, stocks);
   - wrong post-stress memory (the level at r *given stress history*);
   - wrong transients after switches, which recur throughout order, recovery and composition episodes.

   One-step accuracy and the reset transient are minor.
3. **Divergence and integrator drift are the catastrophic risks.** A 1% flow bias in a stock observable (inventory, reservoir level, queue) grows into a huge error by t=4,000. Models must be stable by construction, and stocks need explicit integrator structure.
4. **Part of the test distribution is known** (recovery levels, r/p anchors), and part is likely (the brief contrasts). Covering these turns generalization into interpolation.
5. **Structure error, not noise, will dominate.** The noise is small (PDF), so credits buy *diverse excitation plus one long contiguous run*, not replicates.
6. **Operations can lose the competition by themselves.** A final crash is invisible until results are published. Latest-counts lets a careless late upload overwrite a good one. A reset at the wrong moment destroys a long run.

**Highest leverage, in order:**
- (a) a stable, validated forecaster for all 10 systems;
- (b) one contiguous long run per system, plus corridor and contrast data;
- (c) stable-by-construction models fitted on rollout error, with stock structure;
- (d) system-specific structure only where CV or the public score shows failure;
- (e) aggregation and initial-state refinements.

## 2. Critique of your strategy

### Where you're right (keep these)
- System ID plus experimental design over "a big model". Rollout-based selection. Breadth first; your 10×0.65 vs 6×0.85 arithmetic is exactly right.
- Every experiment answers a question. Credits are scarce. Full logging. A guaranteed fallback per system.
- Gemma's output and per-system specialization are treated as hypotheses. The systems are invented.

### Where you're wrong or need a correction
1. **Initial state (I).**
   - Wrong: "reset gives a fixed reference state, so denoise the observation toward it". The true y0 is randomized (F1).
   - Right:
     - the census tells which observables are fixed and which are randomized;
     - shrink mildly, with an out-of-distribution guard;
     - learn g(y0) only where the y0 twin test shows y0 is remembered;
     - skip y0 work for fixed-hidden-state systems (F3).
2. **Replication (D).**
   - Rarely worth credits: the PDF says the noise is small and the systems are not random.
   - For integrator systems, true replication is impossible because y0 differs.
   - Noise comes free from census observables that are fixed at reset, hold tails, first differences, and same-action prefixes of fixed-state systems. The long run's head replays the pilot, which makes it a free twin and replicate check.
3. **Evaluating on long rollouts is not enough; the fit must be on rollout (output) error too.** One-step fitting fails long horizons for three reasons:
   - exposure bias: compounding errors are never trained on;
   - frequency weighting: equation error over-weights high frequencies, while 4,000 steps need DC gains and slow poles;
   - errors-in-variables attenuation.

   One-step and ARX fits are fine as *initializers*.
4. **Explicit 2-of-3 mechanism labels (E) are a means, not an end.**
   - They earn points only if they change model structure.
   - Excite all three candidates with **dual-use** experiments (the brief contrasts), then decide by ablation on held-out rollouts.
   - "Exactly 2 of 3" helps: two clear positives rule out the third.
   - The A/B/C table per system is kept (§8, updated in each `notes.md`).
5. **Experimental design tools (C).**
   - PRBS and multisine switch too fast for queues, fatigue or depletion to build, and they assume linearity.
   - A 6-control factorial has 64 corners.
   - Fisher or Bayesian optimal design needs a trusted parametric model and many hours.
   - Instead: fixed-segment generated designs, meaning step responses, brief contrasts, one long run with holds, a recovery ladder, an OAT composition block and APRBS on Sobol/corridor levels.
6. **A held-out set (H).** A separate held-out budget is too expensive. Use forward-chaining CV on the long run, "predict before observe" on every new run, and the public leaderboard as the only 4,000-step test.
7. **A Gemma loop** is not worth automating (§3).
8. **Model families (F).** A per-system mechanistic model for all ten doesn't fit ~30 part-time hours. Use one core ladder for all 10 and structure only for ≤3 systems (§6).

### What you're overlooking
- The recovery-level formula and the r/p anchors (F2).
- Horizon composition (F5).
- Reset re-rolling, run-replacement sequencing, and key design (F4).
- **One contiguous long run per system:** slow "continuing responses" are unidentifiable without it.
- Exogenous clocks and prehistory (F6).
- Stock-flow identities: find them free by regression, but hard-code them only with their state feedback (caps, availability). Otherwise a flow bias becomes a b·t level error.
- `predict()` sees the whole schedule, so it can classify the category (a stretch goal).
- The mode-seeking metric (§6.4).
- All-or-nothing ZIP acceptance, and hidden final crashes (F7, F8).
- Unread documents (F9).
- Irreplaceable data: a write-ahead log plus a backup after each run.

## 3. The combined strategy

**Corridor-aware system identification feeding one small, stable-by-construction model ladder for all ten systems, with structure added only where evidence demands it and time allows.**

- **Data (per system, fixed segments):**
  1. free census;
  2. a standalone pilot (r → p → r);
  3. two brief-contrast pairs from reset;
  4. **one contiguous long run** (twin head, then holds, then a recovery ladder, then an OAT block, then APRBS);
  5. generated test-mimic runs;
  6. a reserve.
- **Models:** an open-loop **filter bank (L2)** and a **stable output-error state-space model (L1)** for all 10 systems. Stock and delay structure for ≤3 systems. The median over seeds and bootstraps.
- **Selection:** forward-chaining and leave-one-run-out rollout CV weighted like the test; data-relative stress tests; paired public A/B for structural choices.
- **Operations:** breadth first; byte-identical, publicly verified finals.

### Answers to your 12 challenge questions
1. **Structured ID vs ML.**
   - The core is L1 (Hammerstein–Wiener output-error model with a contraction-basis A) plus L2. A black-box GRU trained from scratch must learn gains and slow poles from ≤2,000 ticks and extrapolate to 4,000, which makes it the riskiest option.
   - If time allows (a stretch goal): a **residual neural state-space model**, meaning the L1 backbone plus an MLP residual initialized to zero, trained by *full* backprop through time on whole runs, with a Lipschitz bound so it can't break stability. This is the SUBNET/dynoNet idea.
   - Transformers: no.
2. **Most information-efficient design.**
   - Per system: pilot ~11–18%, contrasts 15–20%, **long run 30–58%**, test-mimic 0–30%, reserve ~9–10% (see §5 for the exact table).
   - Long contiguous runs beat many short ones because 90% of the score lies beyond t=400. Short runs only buy early-horizon diversity and contrasts.
3. **Many resets.**
   - Free resets give the census, noise estimates and y0 selection.
   - Paid short runs cover ≤10% of scored horizons. Hence one long run plus a few contrast pairs.
4. **Hidden-state dimension.**
   - Hankel singular values are used only to choose candidate orders for L1's N4SID initialization, at most 30 min.
   - The quantity that matters is **memory length**: settle times plus the twin forgetting time. It sets the filter τ grid and the state order.
5. **Kernels.**
   - Yes: L2 *is* a kernel model, with exponential filters plus gamma cascades for delays.
   - Filter states start at the reference prehistory action (price 0.8 for the power grid; r or a fitted constant elsewhere), not at 0, so long filters don't encode time-since-reset.
   - τ can go up to about the longest contiguous run, with a variance-scaled ridge penalty and forward-chaining CV.
6. **Dynamic allocation.**
   - Fixed-segment templates chosen by scale class after the pilot. Then generated test-mimic runs aimed at the weakest CV cell.
   - Query-by-committee (QBC) is a stretch goal, and only with late-horizon weighting.
   - A full Bayesian optimal design engine: no.
7. **Noise.**
   - Output-error loss, which is the maximum-likelihood estimator here.
   - Each run's y0 is fitted jointly (prior = census population prior × measurement likelihood).
   - Pseudo-Huber loss in *physical units ÷ σ_proxy*.
   - No smoothing, no test-time Kalman filter, no paid replicates.
8. **Leaderboard as information.**
   - A determinism test first: re-upload persistence once.
   - Then paired A/B on **structural** choices, accepted at about **1 standard error**: T ≈ max(0.003, 0.16·s_d), with s_d from per-run CV score differences. Use 2 SE for risky or best-of-several picks.
   - No masked or probing uploads.
9. **Schedule.** §10. Public slots are for experiments Wed–Sun. RC1 goes to final Mon 12:30–14:00. RC2 goes to final by Tue 22:00 only if its public score is back and it passes. Wed is corrections only, until 10:30.
10. **Metric.**
    - Near-L1: the **median** is the default aggregate.
    - Mode-seeking applies only when members form clearly separated clusters (gap ≫ σ). There, commit to the densest cluster; never average across it.
    - For an oscillation with unknown phase, the extreme beats the center only if amplitude/σ ≳ 5 (§6.4).
11. **Clues.** F1–F9 and §8: r/p/λ, reset conventions, seasonality, the 0.8 prehistory, named mechanisms, the contrasts, observable kinds (stock vs flow).
12. **Per-system families.**
    - One runtime and one core ladder for all 10.
    - ≤150 lines of per-system features and constraints.
    - Grey-box structure for ≤3 systems, named Thursday from evidence.

**Gemma: don't automate it.** Budget ~45 min all week:
- one structured extraction pass per system over the brief plus documents (mechanisms, units, constraints), cross-checked by Claude;
- occasional second opinions on unexplained residuals.

It never holds the gateway key.

## 4. Experiment framework: proposed → approved → executed → stored → analyzed → compared

There is no database: generated schedule specs (JSON), append-only JSONL, one CSV leaderboard, and one `notes.md` per system.

| Stage | Artifact | What happens | Gate |
|---|---|---|---|
| **proposed** | `systems/<sys>/experiments/E###.json`, generated by `sched.py` from (r, p, λ, bounds, class) | Fields: `question`; `hypotheses` A/B/C with the **predicted signature written first**; `category_tags`; generator + params + seed; `y0_target` (1–2 key observables only); length; `long_run` flag. | No question, no run. |
| **approved** | `status: approved` | Automatic checks: bounds, class-table budget, no open long run on the system, schedule preview. **Predict-before-observe:** current models forecast the run and the forecast is saved. You batch-approve each morning (≈5 min). | Automatic checks + glance. |
| **executed** | `data/runs/<sys>/<run_id>.jsonl` | Takes a per-system lock. Re-roll: best of ≤40 resets by Mahalanobis distance on the key observables, skipped for fixed-state systems. **Reset keys are fresh uuid4.** **Step keys = uuid5(server run_id, t, action hash)**. The write-ahead log (WAL) line holds `run_id` and is fsynced as "sent" before the POST and "ok" after. Transport errors, 429 and 5xx are retried with the same key and backoff; any other 4xx aborts. A long run executes contiguously; `gw.py` refuses resets while a long run is open (explicit override only). | Halts if `budget` + logged steps ≠ 2000. |
| **stored** | `data/manifest.csv` + git commit + backup copy | Manifest row: exp, run_id, steps, y0, sha256. Raw files are never edited. | Commit after every run. |
| **analyzed** | Dated entry in `notes.md` + plots | Settle times (τ90), asymmetry, noise, identity lasso, dead times, periodogram, **predicted vs observed** per hypothesis, and an update of the A/B/C table (evidence for and against, confidence). | Claude drafts, you skim. |
| **compared** | `leaderboard.csv` | Refit the core rungs. Forward-chaining + leave-one-run-out CV. Stress suite. Next run aimed at the weakest cell. | No promotion without CV. No final without a clean public score. |

## 5. Credit-management strategy (per system; credits don't transfer; spend all 2,000 by Sun 20:00)

**Scale class.** The pilot length uses a prior class:
- **SLOW** for epidemic, wildlife, social_contagion and reservoir;
- **MEDIUM** for everything else.

**Gate G1** (Wed night) sets the class for the remaining blocks:
- **FAST:** both transitions settle within 30 steps;
- **SLOW:** still drifting at the end of a hold (slope fitted over the whole tail, with its minimum detectable drift reported), or a clock is suspected;
- **MEDIUM:** otherwise.

### One table: fixed segments, when they run, and totals
| Block (runs in this order per system) | When | FAST | MEDIUM | SLOW |
|---|---|---|---|---|
| **Pilot** (standalone run, typical y0): r → p (λ=1) → r | Wed | 220 (80/60/80) | 280 (100/60/120) | 350 (200/60/90) |
| **Contrast 1** (two arms from reset, y0-matched or exact replicates) | Thu AM | 200 | 200 | 150 |
| **Contrast 2** | Thu AM | 200 | 200 | 150 |
| **Long run, one sitting, no resets** (sections below) | Thu PM (SLOW: Thu PM or Fri AM) | 600 | 900 | 1,150 |
| **Test-mimic runs** (generated from the category generators, forecast before they run, aimed at the weakest CV cell) | Sat | 600 | 250 | – |
| **Reserve** (weakest cell or public-flagged issue) | Sun | 180 | 170 | 200 |
| **Total** | | **2,000** | **2,000** | **2,000** |
| Cumulative by end of day (Wed / Thu / Fri / Sat / Sun) | | 220 / 1,220 / 1,220 / 1,820 / 2,000 | 280 / 1,580 / 1,580 / 1,830 / 2,000 | 350 / ≤1,800 / 1,800 / 1,800 / 2,000 |

**Long-run sections, in order:**
1. **Twin head.** Re-roll y0 to the opposite quantile from the pilot on the key observables, then replay the pilot's first 100–150 actions. This gives the y0 memory time. For fixed-state systems it is a determinism and replicate check, and it measures σₙ.
2. **Holds.** At least one hold of 300–500 steps at an interior or stress point, followed by an r-anchor.
3. **Recovery ladder.** Pulses at λ∈[0.7,1] with shuffled rests from {3, 8, 20, 45, 100, 150}.
4. **OAT composition block.** Each control alone toward p for ~0.5τ90 and back, then the pairs the brief hints share resources, then all together.
5. **APRBS for the remainder.**
   - Holds: log-uniform on [max(3, 0.1τ90), 2τ90].
   - Levels: 40% r/p family, 45% Sobol interior, 15% corners.
   - Each switch changes 1 control (40%), 2 controls (30%) or all controls (30%).

Reservoir: the long run covers ≥730 contiguous ticks, i.e. 2 periods if P=365.

**Reclassification.** If G1 moves a system to a class other than its pilot's prior class, the reserve absorbs the difference in pilot length. The totals stay at 2,000.

**Contrasts.** Each system gets exactly **two** contrast pairs: the brief's named "Compare…" pairs, or the top two in §8. Everything else in the §8 menus is embedded as long-run segments. The reset-rule scope (F4) must allow it before anything runs in parallel.

### Rules
1. **Order effects:** compare window means over ≥20 ticks against a metric-scale threshold (|Δ̄| < 0.1σ_proxy counts as "no effect"), not pointwise noise bands.
2. **y0 memory:** if the twin difference decays within the replayed head, drop y0 work for that system. If it persists, test g(noisy y0) vs g(denoised y0) in CV. If it grows, suspect bistability or a threshold (outbreak, extinction, gridlock): run a small y0 sweep from the reserve before choosing how to aggregate.
3. **Dead or absorbing states:** leave within 50 steps, but visit twice.
4. **Replication:** never pay for pure replicates.
5. **Long run:** exempt from the 25% single-experiment limit.
6. **Census:** never census or re-roll while a long run is open.
7. **Monday:** optionally hold ≤50 credits until Mon 10:00, only for a named RC2 question.

## 6. Model-selection framework: the ladder

### Core ladder: all 10 systems by Friday
| Rung | Model | Notes |
|---|---|---|
| **T3 / L0** | Raw persistence: `nan_to_num(initial)` repeated n times, with no transforms (unconditional last resort). Denoised-ŷ0 persistence as L0. | Pipeline test; floor. |
| **L2** | **Open-loop filter bank** (numpy + `scipy.signal.lfilter`, fits in seconds). Features:<ul><li>exponential filters of each normalized control at τ ∈ {1, 3, 10, 30, 100, 300, (1000 if the long run is ≥1,000)}, starting at the reference prehistory action;</li><li>gamma cascades at the measured dead times;</li><li>filtered \|Δu\| (switching, orientation);</li><li>filtered uᵢuⱼ;</li><li>e^{−t/τ} reset-transient terms;</li><li>y0 terms, only where y0 is remembered;</li><li>periodic terms, only if diagnosed;</li><li>never raw t.</li></ul>Readout: ridge on features + degree-2 products of the top principal components, with a variance-scaled penalty chosen by CV. Features clipped to the training range. | Stable by construction (no feedback). The fit *is* the rollout objective. Boyd–Chua fading-memory approximation. **First model shipped (Thu)** and the fallback tier. Fails on autonomous waves or cycles, reflected integrators and state-dependent time constants. |
| **L1** | **Hammerstein–Wiener output-error state-space model** (torch float64 or scipy): xₜ = A(u)xₜ₋₁ + Bφ(uₜ) + b, y = T⁻¹(Cx + Dφ(u) + d).<ul><li>φ = [u, u², pairwise products, lagged channels].</li><li>N4SID initialization, then a **transform to a contraction basis**: solve AᵀPA − P = −I, set T = P^{1/2}, then A ← TAT⁻¹, B ← TB, C ← CT⁻¹.</li><li>Parameterize A(u) = A₀ + Σuᵢ Nᵢ (bilinear only where the pilot shows state-dependent rates). Enforce ‖A(u_corner)‖₂ ≤ 0.9995 at all 2^m corners. The spectral norm is convex in u, so this covers the whole box **and arbitrary switching**.</li><li>**Stock observables get an explicit integrator channel** (ρ=1 with fitted caps or feedback) instead of a 0.9995 leak.</li><li>x₀ is affine in *physical* ŷ0.</li><li>Full-rollout loss; per-run y0 as nuisance parameters.</li></ul> | Gains, poles, static nonlinearity, stocks. Numpy export with a parity test (<1e-8). |
| **Structure add-ons** (≤3 systems, named Thu from evidence) | Built as features or constraints *inside* L1/L2, not as separate simulators. Likely:<ul><li>**reservoir:** mass balance with spill and dead pool, plus Fourier inflow (P=365 prior; phase fixed or taken from y0 per the census);</li><li>**supply_chain:** integer delay lines plus stock integration with min() withdrawal;</li><li>**hospital_queue:** Δqueue + discharges modeled as a net-inflow submodel (*not* an identity, because arrivals and leavers are unobserved).</li></ul> | Hard constraints (e.g. spend ≤ budget_cap, outflow ≤ requests) only once the data confirms them to within noise. |
| **Aggregate** | **Median** over seeds and run-bootstraps of the chosen rung. Per observable, choose L1, L2 or the median of both by CV. | Simple and robust. |

### Stretch ladder: Sat+, only after all 10 are public-verified on the core, and only for the top-headroom systems
- **L3, residual neural state-space model.** L1 backbone + W₂·tanh(W₁[x; φ]) with W₂ initialized to 0.
  - Spectral normalization so the residual's Lipschitz constant in x is ≤ (1 − ‖A‖)/2.
  - Full backprop through time over whole runs (a few MB), a curriculum only as warm-up, and smooth saturation instead of a hard clamp.
  - Multiple shooting first for oscillatory systems.
- **Compartment skeletons** (2-hour time box each): epidemic SEIR+H with a bed cap; wildlife two-patch predator–prey.
- **Metric-aware aggregation beyond the median** (§6.4). **Category routing**, falling back to the pooled ensemble when classifier confidence is low. **QBC** as late-horizon-weighted continuation chunks.

**Not doing:**
- SINDy (hidden states).
- DMDc, EDMD, Koopman.
- Transformers, seq2seq, GP state-space models.
- Black-box GRUs trained from scratch.
- Gradient boosting as the main forecaster.
- Full mechanistic models for all 10.

### 6.1 Initial state at scoring
1. Estimate σₙ from pilot hold tails and first differences before enabling any shrinkage. The census alone can't separate noise from true spread for randomized observables.
2. Posterior mean in physical space: ŷ0 = μ_c + (Σ_c − N)Σ_c⁻¹(y0_obs − μ_c), with N = diag(σₙ²).
   - Turn it **off** where σₙ² ≪ census variance, since the gain there is negligible.
   - **Out-of-distribution guard:** if |y0_obs − μ_c| > 4σₙ on any observable, use the observation. Scoring initials are only "hidden per episode" and may not follow the dev distribution.
   - Observables fixed at reset take μ_c, subject to the same guard.
3. Training uses the same estimator: population prior × likelihood as each run's nuisance prior. CV therefore tests the exact scoring pipeline.

### 6.2 Fitting with noise
- The loss is computed in **physical units ÷ σ_proxy** per observable, matching the metric. Pseudo-Huber, then a Cauchy fine-tune.
- Weights reflect **time since reset and time since the last switch, by category**. Holds are not up-weighted over transitions.
- No smoothing (it biases step edges). A Kalman filter is used only to seed multiple-shooting nodes (stretch).

### 6.3 Physical guards
- Transforms: log/softplus for non-negative values, logit for [0,1] values.
- Hard-clip to physical bounds. Soft-clip to [min − 0.5·range, max + 0.5·range].
- Actions are clipped to bounds and **mapped by name**.

### 6.4 What the metric implies (the "exploit")
- s(e) = 1/(1+|e|/σ). It is L1-like for |e| ≪ σ, so the median is optimal. For |e| ≫ σ it saturates like σ/|e|, which makes it mode-seeking under *multimodal* uncertainty.
- **Clustered members:** if members form separated clusters (gap ≫ σ, e.g. outbreak vs no outbreak, gridlock vs free flow), commit to the densest cluster at the σ scale and never average across the gap. Example: two equally likely futures |A−B| ≫ σ. Picking one scores ≈0.5; the midpoint scores ≈2σ/|A−B|.
- **Widely spread members:** when uncertainty is ≫ σ (late horizons), the expected-score optimum can lie *between* members. Use E_e[s] with the CV error distribution rather than a cusp kernel. The median is the safe default.
- **Oscillation with unknown phase:** predict near an extreme only if amplitude/σ ≳ 5 (A/σ=10: extreme 0.22 vs center 0.19). For A/σ ≲ 4 the center wins.
- **Magnitude:** a few points on bifurcating or oscillating systems, ~0 elsewhere. Worth doing only in the stretch phase.

## 7. Validation framework: the internal leaderboard

### CV protocol
- **Forward-chaining on the long run.** Train on all short runs + A[:k]. Forecast A open-loop from reset through the *scoring-time* ŷ0 pipeline. Score A[k:] at 3–4 cut points k. This is the only in-house test of extrapolation beyond the seen horizon.
- **Leave-one-run-out** on the short runs (pilot, contrast arms, test-mimic).
- **Weighting:** by the test horizon composition (F5), time since last switch, and category tag.
- **Promotion:** decided by the weighted gain with a **bootstrap over runs and blocks**, not by counting folds.
  - **Recalibrated 2026-09-24 after the L2 v1 public result** (code: `src/gate.py`; evidence: `static/recalibration_v1.json`, `static/gate_retro_v1.json`). With one long run per system no local fold certifies a public gain: in-run folds had predicted 2/8 public v1-vs-v0 directions, no fold beat the constant guess (6/8), forward-chaining ranked systems best (AUC 1.00) but ~+0.1 too high, and the held-out long run shrank gains toward 0. So local folds **screen** and the paired public A/B against the **best-known public model** (`models/best_known.json`, never merely the latest) **decides**:
    - **S1 out-of-run non-inferiority:** hold out the whole long run; candidate and best-known recipes trained on the same short runs (a pilot-only best-known stays fixed); score t ≥ 120 (the first 120 long-run actions replay the pilot) with sustained / recovery / composition weighted equally; gain ≥ −0.01.
    - **S2 in-run:** forward-chaining gain ≥ 0 against the deployed best-known (necessary only; biased toward the candidate).
    - **S3 seeds:** stochastic recipes pass S1 on two disjoint seed sets.
    - **Public decision:** a screened candidate replaces the best-known folder only if its paired public gain over the best-known score is ≥ T (§10.1); otherwise the best-known folder stays. `build/make.py --phase final` accepts only best-known folder hashes (`models/release/best_public/`).
    - Replay on L2 v1 with the correct incumbents: summed public gain +0.274 (promote-all +0.215, never 0, oracle +0.332); one real win missed (hospital_queue, S1 −0.011).
- **Ensemble members:** only models trained *with* the long run.

### Checks
- **Predict-before-observe:** every new run is forecast before it executes. It is the untouched held-out check and gives learning curves. No separate benchmark budget.
- **Proxy score:** mean s(e) at σ_proxy (each observable's pooled spread across all runs; fixed, never refit to public scores), reported at σ × {0.5, 1, 2}.
  - Where σₙ is not ≪ median |e|, compare on hold-averaged targets or subtract the expected noise penalty. Noisy targets blunt the cusp and can flip rankings.
- **Stress suite** (no ground truth; 4,000-step category-generator schedules, constant and corner holds, r/p alternations). Flags are **prompts to inspect, not automatic rejections**:
  - non-finite output;
  - leaving the soft envelope (hard physical bounds are legitimate and never flagged);
  - late drift beyond the extrapolated drift of the longest observed hold (with a confidence interval), or non-monotone or growing drift;
  - oscillation where held data at comparable settings shows none (seasonal systems are compared in same-phase windows);
  - **incremental-stability failure:** rollouts from x₀ and x₀+δ fail to converge.
- **Public score = arbiter** for structural choices, and the only measure of t > 2,000.
- **`leaderboard.csv` columns:** system, version, rung, cv_fc (forward-chaining), cv_loro, cv_{sus, ord, rec, comp}, cv_by_horizon, stress_flags, runtime_s, public_score, final_eligible.

## 8. Ten-system strategy (hypotheses, not facts; revise after reading documents)

Each system's `notes.md` holds the live A/B/C table (evidence for, evidence against, separating experiment, confidence). Below: priors, the **two contrasts** (★), and the probes embedded in the long run.

| System | y0 matters? | Dynamics class (hyp.) | Core rung focus | Structure add-on candidate | Diff. |
|---|---|---|---|---|---|
| ad_auction | Probably no (fixed state) | Driven; static maps + fulfillment queue | L2/L1 (+ caps once verified) | – | 3 |
| market | Probably no (fixed state; verify) | Mixed; pipelines + slow stocks; possible momentum ringing | L2/L1 (2 controls → dense design) | – | 4 |
| traffic | Probably no (roads empty) | Driven queueing network + slow mechanisms | L2 (+ filtered-overload feature), L1 | – | 4 |
| power_grid | Probably no (TCLs fixed at 0.8) | Driven; damped thermostatic-load (TCL) rebound; state-of-charge (SoC) integrator | L1 with lags; care with frequency bias | – | 4 |
| hospital_queue | Yes (queue0) | Driven; bounded queue integrator | L1 with integrator channel + net-inflow submodel | ★ likely | 3.5 |
| reservoir | Yes (level) | Integrator + seasonal forcing + forced nonlinear quality | L1/L2 with mass balance + Fourier inflow | ★ likely | 3.5 |
| supply_chain | Yes (stocks) | Stock-flow; integer delays; min() clips | L1 with delay lines + stock integration | ★ likely | 4.5 |
| epidemic | Yes (cases0) | **Autonomous**; non-fading S depletion | L1 (bilinear); SEIR+H skeleton is a stretch | Stretch | 4 |
| social_contagion | Yes (adopters0) | Mixed; S-curves, onboarding cap, churn echoes | L1 (bilinear: rate = control × stock) | – | 3.5 |
| wildlife | Yes (4 totals) | **Autonomous**; predator–prey, delays, extinction | L1 (bilinear); two-patch skeleton is a stretch | Stretch | 4 |

**Human-time priority after breadth:** the 3 systems with the largest gap between CV ceiling and public score each day. The prior favors the integrator systems (supply_chain, reservoir, hospital_queue), then epidemic.

### epidemic

**Hypotheses**
- SEIR-type model with 3 age groups; dead time 2–6 ticks.
- Closure *redistributes* contacts toward older ages, so hospital load per case rises. Masks act uniformly.
- Bed cap with a waiting list, giving a flat top in hospital_load.
- Vaccination is limited by clinic availability, which falls with hospital load.
- A first wave likely appears in every episode; the tail depends on waning vs burnout.

| Mechanism (inferred from "behavior, developing immunity and postponed gatherings") | Signature if active | Separating experiment |
|---|---|---|
| A Behavior memory (compliance lag / fatigue) | Slower growth-rate response to mask steps than the incubation lag; undershoot after release; drift within holds | ★ **Mask-only vs closure-only pulse** at matched y0 and timing (brief) |
| B Developing immunity | Vaccination effect starts late and continues after the stop | ★ **Vaccination before vs after a restriction pulse** (brief) |
| C Postponed-gathering backlog | Rebound overshoot after closure, growing with pulse length | Long run: short vs long closure pulse |

- **Pilot:** r-hold of 200 steps (natural course).
- **Risks:** rebound-timing ill-conditioning; waning timescale beyond any run; bed cap unidentified if never hit.

### social_contagion

**Hypotheses**
- An onboarding queue limited by a shared workforce.
- Churn goes to a refractory pool, then returns (echoes).
- A plateau under holds; a dead time before first onboarding.

| Mechanism (from "credibility, incentive expectations and cross-community relationships") | Signature | Experiment |
|---|---|---|
| A Credibility | An identical later campaign gets a smaller pool-normalized response after an overload | Long run: seeding 4 → overload 10 → seeding 4 |
| B Incentive expectations | Undershoot after the incentive stops; repeat gain depends on rest length | ★ **Incentive before vs after recruitment** (brief) |
| C Cross-community ties | b keeps rising after bridge → 0, decaying slowly | ★ **Local vs bridge campaign** (brief) |

- **Risk:** the saturation plateau is never reached in our runs. The long run needs one long campaign hold.

### wildlife

**Hypotheses**
- Patches, a juvenile stage, a transit delay line.
- Harvest = min(quota, exposure × prey).
- Habitat raises renewal, more in the north.
- Oscillations are possible; extinction is absorbing.

| Mechanism (inferred; no explicit "three mechanisms" sentence, so check the documents) | Signature | Experiment |
|---|---|---|
| A Shared food renewal | Two-stage habitat response; overshoot after harvest | ★ **Harvest before vs after protection** (brief) |
| B Nursery competition / juvenile lag | Echo at the maturation lag; gap-dependent repeat pulses | Long run: two short hunting pulses 25 vs 80 apart |
| C Settlement competition | Corridor-open runs lose total animals | ★ **Habitat recovery with corridors closed vs open** (brief) |

- **Risks:** phase error over 4,000 steps; unknown split of the hunting quota; extinction.

### reservoir

**Hypotheses**
- Level balance: level₊ = level + inflow − outflow − losses, with spill and dead pool.
- Inflow is periodic in t. **The census decides** whether its phase is fixed at reset (inflow0 constant up to noise) or tied to y0.
- Outflow = min(request × screen factor, available).
- Quality is a two-layer mix set by withdrawal depth, with aeration mixing and a bloom.

| Mechanism (from "groundwater, irrigated land and deposited material may return…") | Signature | Experiment |
|---|---|---|
| A Groundwater/seepage return | Mass-balance residual tracks level and its history | ★ **Equal-volume irrigation-only vs release-only windows** (separates A from B) |
| B Irrigated-land return | Delayed excess inflow plus a quality dip after irrigation only | (same pair) |
| C Deposited-material remobilization | Aeration after an unaerated stratified period transiently *lowers* quality | ★ **Deep flush → aerate vs aerate → deep flush** |

- **Long run ≥730 ticks.**
- **Risks:** the period assumption for t > 2,000 (a 1% period error gives a 0.69 rad phase error at t=4,000); level integrates small biases.

### market (2 controls)

**Hypotheses**
- A sticky dealer quote.
- Non-cancellable order pipelines (2–10 tick dead time).
- Slow warehouses.
- A possible no-trade band under high tax, causing price freezing and hysteresis.

| Mechanism (the brief's three "may" clauses) | Signature | Experiment |
|---|---|---|
| A Settlement funding lock | Depth dips with lagged volume, recovers after the settlement lag; compounding under short rests | ★ **Short-rest vs long-rest pulse pair** |
| B Adverse-move risk-capacity loss | Depth deficit tracks cumulative adverse moves; persistent order difference | ★ **Interest-then-tax vs tax-then-interest** |
| C Performance-chasing | Overshoot or ringing; variance above noise at constant controls | Long run: long constant hold after a joint step |

### ad_auction

**Hypotheses**
- Nested audience segments by breadth.
- win_rate is a rival-bid CDF.
- spend = min(budget_cap, …) (verify).
- Conversions come from a capacity-limited queue: a plateau, then a flat-then-drop drain.

| Mechanism | Signature | Experiment |
|---|---|---|
| A1 Rival capital reallocation | win_rate drifts at a constant action with a non-binding budget; breadth round-trip mismatch | Long run: narrow → broad → narrow hold |
| A2 Exposure fatigue | Reach depletion depends on rest length | Long run: recovery ladder |
| A3 Broad-introduction priming | Conversions/spend differ between broad → narrow and narrow → broad | ★ **Broad → narrow vs narrow → broad at equal, non-binding spend** |

- ★ Second contrast: a **static up/down sweep run** (bid, breadth, budget at ~6 ticks per level), which shows hysteresis.
- **Likely an early high scorer.**

### traffic

**Hypotheses**
- 2 routes × 2 classes, with approach, junction and exit buffers.
- The junction is split by the signal; clearance moves the shared crew from junction to exits.
- Spillback across routes.
- Speed = an EMA of journey times plus the class mix.

**First: resolve control semantics from the pilot plots.** Direction of ramp_metering (r=0, p=1) and toll (r=5, p=0). Does r empty the network?

| Mechanism (named) | Signature | Experiment |
|---|---|---|
| A Route learning | Split shift survives a full drain | Long run: bias → drain → re-probe |
| B Crew fatigue / switching | Drift under an exit-loaded hold with clearance 1; toggling 5/5 vs 30/30 at equal crew-hours differs | Long run: toggle-spacing block |
| C Persistent spillback fronts | Slow recovery with capacity drop after overload; vanishes after a full drain | ★ **Clearance vs signal reversal after stopping arrivals** (brief) |

- ★ Second contrast: **toll vs ramp preparations with similar totals** (brief).

### hospital_queue

**Hypotheses**
- Two-stage tandem service with blocking.
- diagnostic_allocation has an interior throughput optimum.
- An overflow cap; abandonment and deterioration.
- Δqueue + discharges = net inflow (a derived target, not an identity).

| Mechanism (named) | Signature | Experiment |
|---|---|---|
| A Fatigue | Hangover after overtime under saturation; contiguous overtime worse than spaced | ★ **Equal staff-hours, different overtime spacing, at fixed staffing** (brief) |
| B Handover | Staffing step up slower than step down; alternation loss | Long run: staffing ladder at overtime 0 |
| C Returning case mix | Delayed arrival hump after a burst, suppressed by followup | ★ **Follow-up vs none after the same discharge burst** (brief) |

- **Warning:** r/p pulses move staffing and overtime together, which confounds A and B. The long run's OAT block separates them.
- The brief's "diagnostic allocation at fixed staffing" comparison goes in the OAT block.

### power_grid

**Hypotheses**
- load = base(price) + TCL population + charging draw.
- Reserves are SoC integrators with a shared charging link.
- Line temperature derates the interconnector; renewables are curtailed.
- Governors set a frequency offset. **Frequency σ is probably small, so avoid any bias.**
- Filter prehistory = price 0.8.

| Mechanism (inferred from the brief) | Signature | Experiment |
|---|---|---|
| A TCL synchronization / rebound | Overshoot or oscillation after a price step; repeat pulses depend on phase | ★ **Long vs short price pulse** (price-only) |
| B Reserve depletion + shared charging | Reserve footprint vanishes at dispatch 150 / charging 0; charging draw appears in load | ★ **Charge before vs after dispatch** |
| C Interconnector thermal derating | renewable_share drifts under heavy import at a constant action | Long run: hold at price 0 + interconnector 1, then 0.2 rests |

- **Risks:** TCL phase accumulation; reserve exhaustion timing.

### supply_chain (hardest)

**Hypotheses**
- Supplier stock = 2 hidden class stocks in fixed shares.
- Dispatch = min(order × mix, class stock).
- FIFO **integer delay lines**.
- lead_time_buy is probably rush handling (verify its direction in the pilot).
- A rework loop; overflow is counted in shipments.
- **The largest integrator-drift risk of all ten systems.**

| Mechanism (named) | Signature | Experiment |
|---|---|---|
| A Congested transport + rework | Superlinear clearing time; a second arrival wave after rushed bursts | ★ **Rush before vs after dispatch** (brief) |
| B Machine heat/wear | Inflow declines under a production 1.5 hold; a maintenance pause restores more than an idle pause | Long run: hold, then maintenance pause vs idle pause at fixed mix (brief) |
| C Adaptive production commitments | Inflow lags and persists after order steps at fixed effort | ★ **Equal orders in opposite production sequences** (brief) |

- The OAT block in the long run finds the integer dead times and whether retail has sales.

## 9. Repo architecture (flat, fast, no framework)

```
instalily hackathon/                   # git; secrets only in ~/.groundtruth.env (outside repo)
├── kit/                               # participant kit, untouched
├── static/<sys>/{brief,documents}.json
├── src/
│   ├── gw.py       # ONLY code that holds the gateway key: fresh uuid4 reset keys; step key = uuid5(run_id,t,action_hash);
│   │               #   WAL with run_id per line; same-key retry/backoff; per-system lockfile; long-run reset guard;
│   │               #   best-of-N re-roll; budget reconciliation; `status`
│   ├── census.py   # priors, fixed-vs-random, t=0 relations, unique-run_id assertion
│   ├── sched.py    # pilot, contrast pairs, long-run generator (twin head/holds/ladder/OAT/APRBS), category_mimic(4000)
│   ├── data.py  score.py  cv.py (forward-chaining + LORO)  stress.py
│   └── train/      # L2 (numpy/sklearn), L1 (torch float64 or scipy), add-ons, export.py (npz + parity test)
├── runtime/gtrt.py # numpy-only forward passes, median aggregate, ŷ0 estimator, guards, T0→T1→T2→T3 fallback
├── systems/<sys>/{notes.md, experiments/E###.json, plots/}
├── data/{census,runs}/<sys>/*.jsonl   data/manifest.csv   data/locks/
├── models/<sys>/<id>/{config.json, model.npz, meta.json, metrics.json}
├── build/make.py   # inline runtime → one self-contained predict.py per system; deterministic zip; folder sha;
│                   #   per-system slot check (all-or-nothing); final-eligibility check; secret scan; no junk files
├── build/harness.py# uv --python 3.12 with pinned deps (Docker --cpus 2 --memory 3g --network none before finals);
│                   #   fresh subprocess per folder; 40 synthetic + adversarial episodes
├── subs/ledger.jsonl  subs/zips/<sha>.zip   # every upload forever: phase, folder hashes, receipt, score, latency
└── leaderboard.csv    Makefile (census, pilot, fit, build, harness, status)
```

**`predict.py` contract (every system)**
- **Header:** set the `*_NUM_THREADS=1` environment variables, then import numpy, then `threadpoolctl.threadpool_limits(1)` if importable, then start the timer.
- **Loading:** lazy-load `model.npz` with `allow_pickle=False` from `Path(__file__).parent`.
- **Gating:** gate on the observable set, never on the `family` string.
- **Inputs:**
  - Output keys = `initial`'s keys.
  - `n = len(interventions)`.
  - Map actions by name; clip them to bounds.
  - Fill a missing action with the r value.
- **Tiers:** T0 primary → T1 L2 → T2 denoised persistence → **T3 raw `nan_to_num(initial)` persistence** (no transforms; runs inside the outermost `except`, cannot fail).
  - Each tier's output is validated (shape, finite, envelope), with splicing at the failure step.
  - The outer function never raises.
- **Time guards:** skip T0 once >700 s have passed since import, T1 after 1,000 s. Also a per-episode 20 s abort.
- **Output:** Python floats.
- **Forbidden:** print, file writes, sibling imports, pickles, sklearn at inference, `np.NaN`/`np.float_`, solve_ivp in loops, float32.
- **Harness adversarial cases:**
  - initial = 0, negative, exactly 1 for [0,1] observables, 10× the census max, NaN;
  - missing or extra action keys;
  - int-typed actions;
  - n = 1 and n = 5,000;
  - bang-bang schedules.
- **Local target:** ≤150 s and ≤500 MB for 40×4,000.

## 10. Day-by-day plan (Toronto time; about 5 h/day; S1/S2/S3 = the day's 3 slots per system)

| Day | Research (cumulative per system) | Modeling / engineering | Uploads |
|---|---|---|---|
| **Wed 23** | Census, documents, API test (≤2 credits), **pilots for all 10** (≤350) | Minimal gw.py, census analysis, pilot plots, G1 classes | **S1 within the first 30 min: persistence for all 10** (pipeline, baseline, latency, receipt fields). S3 evening: byte-identical persistence re-upload on 1 system (**determinism test**). Nothing after 23:40. |
| **Thu 24** | **Contrast pairs** (AM); **long runs** (PM; SLOW may slip to Fri AM) | L2 for all 10; make.py + harness; forward-chaining CV; name ≤3 structure targets | **L2 v0 for all 10** (PM); second slot for fixes |
| **Fri 25** | SLOW long runs if not done | **L1 for all 10** (contraction basis, integrator channels); stress suite; identities and delay lines for the ≤3 targets | Best core rung per system; A/B only where CV is ambiguous |
| **Sat 26** | **Test-mimic runs** (FAST/MEDIUM) | Finish structure add-ons. **Stretch only if all 10 are public-verified on the core:** L3 or a skeleton for top-headroom systems | Structural A/B |
| **Sun 27** | **Reserve; all credits spent by 20:00** | Refit on all data; **freeze RC1**; Docker harness | **S1 RC1 for all 10**; S2/S3 fixes |
| **Mon 28** | (≤50 by 10:00, optional) | RC2 only for clear CV + public headroom | S1 ≤10:30 public only if needed. **S2 12:30–14:00 FINAL = RC1 for all 10, byte-identical per folder.** Check the receipt shows phase = final and lists all 10. S3 is held until that is verified, then public RC2. |
| **Tue 29** | – | RC2 only; nothing structural after 14:00 | **Public RC2 by 14:00** (S1/S2). **S3 FINAL by 22:00** only for systems whose RC2 public score is back by 21:00 *and* passes §10.1; otherwise RC1 stays. make.py checks slots first. |
| **Wed 30** | – | – | Corrections only (a receipt missing a system or showing the wrong phase). **Hard stop 10:30.** Keep ≥1 slot spare. |

### 10.1 Public-score decision rule
- **Determinism test first.**
  - If the persistence re-upload gives an identical score, the 40 public episodes are fixed and A/B comparisons are exactly paired.
  - If not, rely on CV and unpaired standard errors from per-episode score spread.
- **Accept a structural candidate** when the paired public gain ≥ **T ≈ max(0.003, 0.16·s_d)** (about 1 SE; s_d = SD of per-run score differences in CV) and the CV gain ≥ 0.
- Require **about 2 SE** if the candidate adds operational risk or was the best of several tries.
- A public loss with a CV win means the validator is miscalibrated for that system: investigate, don't accept.
- Public slots arbitrate only structural choices (rung, mechanism variant, aggregation, add-ons). Continuous knobs are tuned locally only.
- A nonzero score doesn't prove the primary tier ran. Compare it with that system's known persistence and L2 scores.
- **No masked, probing or σ-calibration uploads.**

## 11. Day-1 exact checklist (Wed Sep 23, from ~13:00; durations include ~1.5× slack)

1. **Credentials and repo (15 min).**
   - Download the gateway key.
   - Write `GROUNDTRUTH_GATEWAY_URL`, `GROUNDTRUTH_KEY` and `GEMMA_API_KEY` to `~/.groundtruth.env`.
   - `git init`; copy the kit to `kit/`.
   - Pin Python 3.12 via `uv` everywhere.
2. **S1 upload now (20 min).**
   - Write a 15-line `predict.py`: raw persistence with `nan_to_num`, no family check.
   - Copy it into 10 folders named exactly by system ID.
   - Smoke-test one fake episode under `uv run --python 3.12 --with numpy==2.3.5 …`.
   - Zip without junk files and **upload to public for all 10**.
   - Ledger it, and note time-to-score and the receipt fields.
3. **Free reconnaissance (15 min).**
   - `budget()` for all 10 should be 2000; record the fields.
   - Save `brief()` and `documents()` to `static/`, and diff the briefs against `briefs.md`.
4. **Minimal gw.py (60–90 min).** Contents:
   - fresh uuid4 reset keys;
   - step key uuid5(run_id, t, action_hash);
   - JSONL WAL with run_id;
   - same-key retry and backoff;
   - budget reconciliation;
   - lockfile;
   - long-run reset guard;
   - `status`.

   Skip the fake simulator and the plateau rule; pilots are fixed-length.
5. **API semantics test (≤2 credits).**
   - An out-of-bounds step is refused and free.
   - Step with key K (budget 1999); resend K and get the same observation, no charge.
   - Resend K with a *different* payload (expect an error).
   - Resend a reset with the same key (same run?).
   - Reset system A, then reset B, then step A's run: **is replacement per system or global?**
   - After a reset on the same system, the old run_id is refused.
   - Record step and reset latency.
   - **If replacement is global, all paid runs are serialized and §10 is re-timed. If a resend double-charges, the resume policy becomes "abandon the run on an uncertain outcome".**
6. **Census (30 min).**
   - 50–100 resets per system, ≤5/s, backing off on 429. Assert that run_ids are unique.
   - Per observable: fixed vs randomized, prior range, t=0 relations.
   - Reservoir: is inflow0 fixed? (That decides the seasonal phase anchoring.)
7. **Documents (30 min).**
   - Claude summarizes each system's documents into `notes.md`, flags contradictions with §8, and seeds the A/B/C tables.
   - Optional: one Gemma extraction pass.
8. **Pilots for all 10 (~30 min of attention, ~3,100 credits: 4 SLOW-prior × 350 + 6 × 280).**
   - Fixed segments from the §5 table, at a typical y0 (best-of-40 re-roll on the key observables; skipped for fixed-state systems).
   - Watch the first one live, and kill and resume it once to prove the WAL works.
   - Then run in parallel (≤4 systems at a time) only if F4's replacement is per system.
   - Plot every pilot. Check control semantics (traffic ramp/toll, supply-chain lead_time_buy), dead times, same-tick feedthrough, and σₙ from the hold tails.
9. **Wrap-up (20 min).**
   - S3: byte-identical re-upload of the persistence folder for 1 system (determinism test).
   - Commit and back up `data/`.
   - Assign the G1 classes.
   - Generate Thursday's contrast and long-run specs with `sched.py` for morning approval.

**Deferred to Thu AM:** L2 fitting, make.py inlining, the full harness.
**Mandatory today:** steps 1–8.

## 12. Top risks

| Risk | Mitigation |
|---|---|
| Invisible crash or timeout in final | Self-contained `predict.py`; T3 fallback that cannot fail; pinned and Docker harness with adversarial initials; byte-identical per-folder rule; receipt check (phase + all 10) |
| A reset kills a long run, or replacement is global | API test Day 1; per-system lock; long-run reset guard; long runs in one sitting |
| Data loss or double charge | WAL with run_id; fresh reset keys; run_id-scoped step keys; reconciliation; backups |
| Long-horizon drift or divergence | L2 open-loop; contraction-basis L1 with corner norm bounds (switching-stable); integrator channels; data-relative stress flags; public arbitration |
| Running out of hours | Core ladder only until all 10 are public-verified; generated designs; 2-hour time boxes; depth only on the top 3 headroom systems |
| Misread control semantics | Pilot plots before any contrast design |
| Oscillation or bifurcation (power grid, wildlife, market, traffic, epidemic) | Median by default; cluster-commit only for separated clusters; stretch aggregation |
| Overfitting public or census priors | ~1 SE rule on structural choices only; out-of-distribution guard on ŷ0 shrinkage |

## 13. Recommendation

**Build first**
1. A persistence `predict.py` (upload it for all 10 in the first 30 minutes).
2. The minimal `gw.py` (the only code allowed to spend credits: run_id-scoped keys, WAL, lock, long-run guard).
3. The census.

Then, on Thursday:
4. The **L2 filter bank for all ten systems**, with make.py and the pinned harness.

On Friday:
5. **L1 (contraction-basis output-error state-space model) for all ten.**

**Run first**
1. The free census and documents.
2. The **≤2-credit API semantics test**, which checks key replay and whether reset replacement is per system or global.
3. The fixed-length **pilot (r → p → r)** on all 10 systems.

Contrasts follow on Thursday morning, and each system's **single contiguous long run** on Thursday afternoon.

**Deliberately not yet**
- L3, compartment skeletons, category routing, QBC and mode-seeking aggregation, until all 10 are public-verified on the core.
- The kit's 128-step random probe and its non-resumable client.
- Gemma automation.
- Fisher or Bayesian optimal design.
- PRBS or multisine.
- Masked or probing uploads.
- Any reset while a long run is open.
- Any final upload before Mon 12:30.
- Any final artifact that hasn't scored as expected in public.
