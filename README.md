<div align="center">

<img src="assets/hero.svg" width="100%" alt="Black-Box System Identification. Google DeepMind × InstaLILY Hackathon, Toronto 2026. Top 10, invited to present at the finalist Demo Day. Mean public score rose from 0.34 to 0.77 (+126%) across 10 black-box simulators, each forecast 4,000 steps open-loop. The chart shows a reservoir's water level over a 1,150-step experiment: noisy simulator readings in off-white and, in orange, a forecast that was committed to git before the experiment ran.">

<br>

**[The challenge](#the-challenge)** · **[How it works](#how-it-works)** · **[Modeling](#modeling-approaches)** · **[Results](#results)** · **[Reproduce](#reproducing-the-results)** · **[Demo Day](#hackathon--demo-day)**

</div>

<br>

Ten simulators with hidden equations. For each one I had 2,000 paid simulator steps to run experiments. Then I had to submit a self-contained Python forecaster that predicts every output for **4,000 steps ahead**, given only the first noisy reading and the full future schedule of control inputs, with nothing fed back along the way.

I built a system-identification pipeline in Python, NumPy and SciPy. It has four parts:

- a **budget-safe experiment client**;
- **pre-registered experiments** that tested competing hypotheses about each system;
- a **ladder of models**, from ridge-regression filter banks to stable state-space models;
- **mechanistic submodels**, such as SEIRS compartments, stock-flow balances and queue drains, written once the data showed the structure.

Over six days of uploads the mean public leaderboard score went from **0.342 to 0.772**. The entry placed **Top 10** at the Google DeepMind × InstaLILY Toronto hackathon and was **invited to present at the finalist Demo Day**.

<br>

## Key results

| | |
|---|---|
| **Systems** | 10 black-box simulators, 40 control inputs and 31 observed outputs in total |
| **Research budget** | 2,000 simulator steps per system; 19,672 of 20,000 spent |
| **Forecast task** | 4,000 steps open-loop, 40 hidden episodes per system, scored against noiseless truth |
| **Mean public score** | **0.342 → 0.772** (persistence baseline → best submitted forecasters) |
| **Absolute improvement** | **+0.430** in mean score (the score runs from 0 to 1) |
| **Relative improvement** | **+126%** (0.772 / 0.342 − 1) |
| **Placement** | **Top 10**, invited to present at the finalist Demo Day |

Every score in this README comes from the public development leaderboard, recorded upload by upload in [`subs/ledger.jsonl`](subs/ledger.jsonl). The final rankings used a separate private phase, and no final-phase score is recorded in this repository. The last 0.050 of the public gain (0.722 → 0.772) came from variants picked by their public score, so it is the part most likely to overstate accuracy on unseen episodes. See [Limitations](#limitations).

<br>

## The challenge

Each simulator is a hidden dynamical system: an epidemic, a market, a traffic network, a power grid, a supply chain, a predator–prey ecosystem, a reservoir, an ad auction, a social network and a hospital queue. The organizers published only a short brief for each one: the controls you can set, the outputs you can observe and their bounds. The brief also named three candidate "memory" mechanisms, of which exactly two are active. The equations, parameters and hidden state are never revealed.

This is **system identification**: learning a model of a dynamical system from input-output experiments. In general form,

$$
x_{t+1} = f(x_t, u_t), \qquad y_t = g(x_t) + \varepsilon_t ,
$$

where $`u_t`$ are the control inputs (for example school closures or toll prices), $`x_t`$ is a hidden state of unknown size, and $`y_t`$ are noisy readings. The task is to learn enough of $`f`$ and $`g`$ to simulate the system forward.

<details>
<summary><b>The ten systems: controls and observables</b></summary>
<br>

| System | Controls (inputs) | Observables (outputs) |
|---|---|---|
| Epidemic | school closure, mask mandate, vaccination rate | daily cases, hospital load |
| Market | interest rate, transaction tax | price, volume, depth |
| Traffic | signal timing, lane closure, toll, ramp metering, freight priority, clearance effort | flow and speed on two routes |
| Power grid | price signal, reserve dispatch, charging allowance, interconnector | load, frequency, renewable share |
| Supply chain | order quantity, lead-time buy, product mix, production / receiving effort, maintenance | shipments, supplier inventory, retail inventory |
| Wildlife | hunting quota, habitat protection, corridor access | prey and predators in two regions |
| Reservoir | release rate, irrigation allocation, withdrawal depth, aeration | level, inflow, outflow, quality |
| Ad auction | bid, budget cap, targeting breadth | win rate, spend, conversions |
| Social contagion | seeding, incentive, bridge outreach | adopters in two communities |
| Hospital queue | staffing, elective scheduling, diagnostic allocation, urgent priority, overtime, follow-up capacity | wait time, queue, discharges |

</details>

**What makes it hard**

- **Open-loop horizon.** The forecaster receives the first noisy reading and all 4,000 future actions at once. Errors compound with no correction.
- **Tiny budget.** 2,000 research steps per system, against 160,000 scored steps (40 episodes × 4,000). Every step costs a credit, including waiting for the system to settle.
- **Memory.** Saturation, depletion, fatigue and committed pipelines mean the same action can have different effects depending on history. The hidden scoring episodes deliberately test **sustained holds, action order, recovery spacing and combined controls**.
- **Strict runtime.** The submission is plain Python 3.12 with NumPy, SciPy, scikit-learn and joblib only. It gets 2 CPUs, 3 GiB of RAM and **1,200 s for all 40 episodes**, with no network access and no model calls.

**Scoring.** For every observable and tick, the leaderboard awards

$$
s = \frac{1}{1 + |\hat y - y^{\star}| / \sigma}
$$

against the **noiseless** truth $`y^{\star}`$, with a fixed per-observable scale $`\sigma`$ that is not disclosed. Scores are averaged over ticks, observables and episodes. The overall score is the mean over all ten systems, and a missing system scores zero.

<br>

## How it works

```mermaid
flowchart LR
    subgraph EXP["1 · Experiments: 2,000 paid steps per system"]
        direction TB
        GW["Gateway client<br/>idempotent keys, write-ahead log,<br/>budget reconciliation"]
        CEN["Census<br/>60 free resets per system"]
        P1["Pilot<br/>rest → stress → rest"]
        P2["Contrasts<br/>pre-registered A/B arms"]
        P3["Long run<br/>1,150 steps, one reset"]
        EXT["Extensions<br/>sealed forecasts first"]
        GW --> CEN --> P1 --> P2 --> P3 --> EXT
    end
    subgraph MOD["2 · Model ladder"]
        direction TB
        L0["Persistence<br/>floor"]
        L2["Ridge filter bank<br/>L2"]
        L1["Modal state-space<br/>L1"]
        ST["Mechanistic layers<br/>SEIRS, stock-flow, queues"]
        L0 --> L2 --> L1 --> ST
    end
    subgraph VAL["3 · Validation and release"]
        direction TB
        GATE["Local gate<br/>hold out the long run,<br/>forward-chaining folds"]
        HAR["Offline harness<br/>pinned Python 3.12,<br/>59 cases per system"]
        AB["Public A/B upload<br/>3 slots per system per day"]
        GATE --> HAR --> AB
    end
    EXP --> MOD --> VAL
    AB -- "score → ledger" --> MOD
```

**1. Talk to the simulators without wasting a credit.** [`src/gw.py`](src/gw.py) wraps the research API. Every step carries a deterministic idempotency key, so a retried request is never charged twice. Every request is written to a write-ahead log before it is sent. After each session the server's remaining budget must equal 2,000 minus the logged steps, or the client refuses to continue. A 2-credit API test confirmed the semantics before any real spending: replays are free, a conflicting payload gets HTTP 409, and an out-of-bounds action gets HTTP 422 and is not charged.

**2. Spend the budget on questions, not data volume.** Resets are free, so a 60-reset census per system measured the distribution of initial readings. Then the paid steps went to experiments designed to answer specific questions:

| Phase | Steps per system | Purpose |
|---|---|---|
| Pilot (P1) | 280–350 | rest → full stress → rest: time constants, dead time, overshoot, noise level |
| Contrasts (P2) | 300 | two A/B pairs from the brief's candidate mechanisms, e.g. short vs long rest between identical pulses, or interest-then-tax vs tax-then-interest |
| Long run (P3) | 1,150 | one sitting: a replay of the pilot from a different start, a 300-step hold, repeated stress with varying recovery, one control at a time, then random multi-level inputs |
| Extensions (W1/W2) | 130–270 | continuations aimed at the weakest model regimes, with sealed forecasts committed before the steps ran |

Before each paid experiment, the current model's forecast was saved and committed to git. The comparison afterwards ([`src/compare.py`](src/compare.py), [`static/compare_P2P3.json`](static/compare_P2P3.json)) is therefore a true out-of-sample test, not a refit.

**3. Analyze, then choose structure.** Pilot analysis ([`src/pilot_report.py`](src/pilot_report.py)) extracted plateaus, rise and fall times, dead time, drift and overshoot for every observable. Per-system notes in [`systems/<system>/notes.md`](systems/market/notes.md) track each hypothesis, the experiment that tests it and the verdict.

**4. Climb the model ladder.** Start with cheap, stable, general models. Add mechanistic structure only where held-out data shows a systematic miss (next section).

**5. Validate locally, then let the leaderboard decide.** Early in the week the public score disagreed with in-run cross-validation. Local folds predicted only 2 of 8 public directions ([`static/recalibration_v1.json`](static/recalibration_v1.json)). The promotion rule was rebuilt around that finding ([`src/gate.py`](src/gate.py)):

- the local gate holds out the entire long run and requires no loss on forward-chaining folds;
- a candidate then has to beat the incumbent on the public leaderboard by at least **+0.005** before it replaces it.

**6. Package and prove it runs.** [`build/make.py`](build/make.py) builds a deterministic ZIP, hashes every folder into the ledger, and scans for credentials. [`build/harness.py`](build/harness.py) then runs every folder exactly as the grader would: a fresh pinned Python 3.12 process, optionally in Docker with `--network none --cpus 2 --memory 3g`. It runs 40 synthetic and 10 census-initial 4,000-step episodes, plus adversarial inputs (NaN, zero and 10⁹ initial readings; 1- and 5,000-step schedules; integer and extra-key actions). It checks determinism and input mutation. With `--expect-primary`, it fails any episode that was silently served by a fallback.

**7. Submit, record, repeat.** 26 public uploads over six days, each recorded with its folder hash and receipt in the append-only [`subs/ledger.jsonl`](subs/ledger.jsonl). Uploading the same folder twice gave identical scores (0.3052 twice, and 0.7303 again on a later restore), which confirmed that scoring is deterministic.

<br>

## Modeling approaches

Different systems needed different models because their memory works differently:

- reservoir inflow follows a fixed river cycle;
- epidemic cases rise and fall through infection, recovery and waning immunity;
- market depth is a stock that drains and refills;
- traffic switches between free-flow, congested and empty regimes.

One model family could not cover all of these. The approach was a shared ladder of general models, with system-specific mechanistic layers added on top.

### L2 · Ridge regression on a filter bank

The first model treats each output as a linear readout of exponentially filtered inputs, so the response to a step change is a sum of exponentials with fixed time constants. In the pilot-only version (**L2 v0**, [`runtime/l2_predict.py`](runtime/l2_predict.py), [`src/l2.py`](src/l2.py)), the controls are first projected onto one "corridor" coordinate $`\lambda_t`$: the normalized distance between the rest action and the stress action. That coordinate is then filtered at six time scales:

$$
f^{(\tau)}_t = \tfrac{1}{\tau}\,\lambda_t + \left(1 - \tfrac{1}{\tau}\right) f^{(\tau)}_{t-1}, \qquad \tau \in \{1, 3, 10, 30, 100, 300\}.
$$

The features are:

- the six filters, clipped to their training range;
- reset transients $`e^{-t/\tau}`$;
- eight pairwise filter products;
- a seasonal term for the reservoir, whose period was fitted at 67.75 steps.

The readout is ridge regression on standardized features, with heavier penalties on the product terms:

$$
\hat y_t = \bar y + z_t^{\top}\beta, \qquad \beta = \arg\min_\beta \lVert y - \bar y - Z\beta \rVert^2 + \alpha\, \beta^{\top} \mathrm{diag}(\pi)\, \beta, \qquad \pi \in \{1, 4\}.
$$

The penalty $`\alpha`$ and the variant are selected per observable by forward-chaining inside the pilot: fit on the first $`k`$ steps, forecast the rest open-loop, and score with the competition formula.

**L2 v1** ([`src/l2v1.py`](src/l2v1.py)) adds:

- filters for each control separately, at $`\tau`$ up to 1,000;
- filters of $`|\Delta u|`$, which capture switching costs;
- filtered control interactions;
- an optional initial-state block;
- an optional block of PCA-quadratic features.

It is used only where it beat v0 on held-out folds by at least 0.01, with a bootstrap probability above 0.8.

> **Why a filter bank first:** it has no feedback loop, so it cannot diverge over 4,000 steps. It fits in seconds, and its time constants span the range seen in the pilots. It took the mean public score from 0.342 to 0.591 in two uploads.

### L1 · Modal state-space model (stable by construction)

L1 ([`src/l1.py`](src/l1.py), [`runtime/l1_predict.py`](runtime/l1_predict.py)) is a linear state-space model in diagonal (modal) form. It has three complex modes, driven by normalized controls $`\tilde u_t`$ and their squares:

$$
z_t = \Lambda z_{t-1} + (I - |\Lambda|)\,(B\phi_t + b), \qquad
\hat y_t = \mathrm{Re}(C z_t) + D\phi_t + d, \qquad
\phi_t = [\tilde u_t,\ \tilde u_t^{2}],
$$

$$
\lambda_j = r_{\max}\, \sigma(\nu_j)\, e^{i\theta_j}, \qquad r_{\max} = 1 - 1/300 .
$$

- **Stability for any schedule.** The parameterization keeps every eigenvalue inside the disk of radius $`1 - 1/300`$, so the longest time constant is 300 steps. Because the update is a convex-type combination, each mode stays bounded by $`\max(|z_0|, \sup_t |B\phi_t + b|)`$. No input schedule can make the rollout blow up, however long it is.
- **Initial state.** The hidden state starts from the observed initial reading, $`z_0 = \bar x + K s_0`$, where $`s_0`$ is the standardized initial reading clipped to the range seen in training.
- **Output-error fitting.** The model is trained on full open-loop rollouts, matching how it is scored, using a pseudo-Huber loss with horizon weights. Exact adjoint gradients are checked against finite differences in [`tests/test_l1.py`](tests/test_l1.py), and the optimizer is L-BFGS-B.
- **Ensemble.** Five seeds; the forecast is their element-wise median.

L1 passed the local gate on epidemic, power grid and ad auction, and lifted the mean to 0.627.

### Mechanistic layers

Once the long-run data showed *where* the general models failed, each failure was replaced by an explicit physical law, fitted on real runs and checked on held-out folds. Layers compose sequentially. Each one rewrites only the observables it owns, and only in the regime where its law was verified. If it raises an error or produces a non-finite value, it is skipped ([`src/structure.py`](src/structure.py), [`src/layers/`](src/layers)).

**Epidemic: SEIRS with vaccination and a hospital-bed path** ([`src/layers/epidemic_seirs.py`](src/layers/epidemic_seirs.py)). This is a discrete-time compartment model with 11 parameters, fitted by multi-start bounded least squares in log space:

$$
\beta_t = \beta_0 (1 - k_m\,\text{mask}_t)(1 - k_c\,\text{closure}_t), \qquad
\text{inf}_t = \min\{\beta_t S_t (I_t + \iota),\ S_t\}, \qquad
\text{vac}_t = \min\{k_v v_t S_t,\ S_t - \text{inf}_t\}
$$

$$
\begin{aligned}
S_{t+1} &= S_t - \text{inf}_t - \text{vac}_t + \omega R_t, &
E_{t+1} &= E_t + \text{inf}_t - \sigma E_t, \\
I_{t+1} &= I_t + \sigma E_t - \gamma I_t, &
R_{t+1} &= R_t + \gamma I_t - \omega R_t + V_t, \qquad V_{t+1} = \text{vac}_t,
\end{aligned}
$$

with daily cases $`= N\sigma E_t`$. The fitted model says masks cut transmission by about 37% and school closures by about 11%. Hospital beds follow a delayed, capacity-limited stock fed by past cases:

$$
H_t = \min\{(1 - 1/T) H_{t-1} + a\,C_{t-1-d} + W_{t-1},\ H_{\text{cap}}\}
$$

Overflow above $`H_{\text{cap}}`$ waits in a queue $`W`$. The fractional admission lag ($`d = 8.25`$ steps) was set by public A/B.

**Stock-flow balances.** Several systems have quantities that only change through inflows and outflows:

- **Market volume** is a trade-flow stock, $`v_t = a v_{t-1} + (1-a) q_t`$, with $`a \approx 0.69`$ measured from the first step of every run. Excess trades $`q_t`$ follow the recent price speed and shrink under transaction tax ([`src/layers/market_trade_stock.py`](src/layers/market_trade_stock.py)).
- **Market depth** relaxes toward a target set by tax and interest.
- **Reservoir level** is a leaky volume balance. It has bank storage, a spill cap, and an outlet whose capacity is fouled by recent aeration. Inflow follows a reset-locked river cycle.
- **Supply chain** runs a deterministic order state machine (dead time 3, an empty-transport gate, supplier capacity) and retail stock balances ([`src/layers/supply_chain_order0.py`](src/layers/supply_chain_order0.py)).

**Queues and capacity.**

- **Hospital queue** gets a mass-balance lower envelope, a post-overload drain whose capacity recovers exponentially, and Little's-law bounds on wait time ([`src/layers/hospital_queue_rdrain.py`](src/layers/hospital_queue_rdrain.py)).
- **Traffic** gets an empty-network gate, a steady demand-flow law under toll and metering, and a settled speed–flow law. It also models drain and route-starvation regimes in which one route blocks the other ([`src/layers/traffic_demand_flow.py`](src/layers/traffic_demand_flow.py)).

**Populations and audiences.**

- **Wildlife** uses a regime-gated θ-logistic harvest law, $`x_{t+1} = x_t + r x_t\,(1 - (x_t/k)^{\theta}) - \min(q, e x_t) - \dots`$, plus a slew-limited predator response.
- **Social contagion** uses a 19-parameter adoption model with Erlang onboarding queues, pool depletion, cross-community word of mouth and churn ([`src/layers/social_contagion_compartments.py`](src/layers/social_contagion_compartments.py)).
- **Ad auction** models spend as $`\min\{\text{cap},\ \text{win} \cdot (1 - e^{-\text{bid}/\beta}) \cdot \text{opportunity}\}`$, with depletion of reachable audience bins ([`src/layers/ad_auction_reach.py`](src/layers/ad_auction_reach.py)).

These layers moved the mean from 0.627 to 0.722, the biggest single stage after the first models.

### Stability and safety

| Guard | Where |
|---|---|
| Eigenvalues bounded by $`1 - 1/300`$ and bounded inputs, so rollouts are bounded | L1 parameterization |
| Feedback-free features, clipped to the training range | L2 |
| Outputs clipped to the observed range ± 50% of its width, ratios to [0, 1], stocks ≥ 0 | every model, every layer |
| Initial readings clipped to the training range; NaN controls replaced by the rest action | every model |
| A layer that raises or returns a non-finite value is skipped | `structure()` |
| Persistence fallback on any exception, a mismatched observable set, or more than 1,000 s elapsed | every shipped `predict.py` |
| 48 stress schedules of 4,000 steps each: non-finite output, clip rate, late drift | [`src/stress.py`](src/stress.py) |

<details>
<summary><b>What each final forecaster is made of</b></summary>
<br>

| System | Public score | Base model | Mechanistic structure on top |
|---|---:|---|---|
| Ad auction | 0.899 | L1, used as a driver | rival-pressure win model, reach depletion, spend cap, pacing throttle, per-bin conversion funnel |
| Reservoir | 0.883 | L2 v0, quality only | volume balance with bank storage, spill cap and aeration-fouled outlet; river cycle; crest at capacity |
| Traffic | 0.808 | L2 v0 | empty gate, demand-flow law, speed–flow law, route starvation, hold relaxation, over-drain |
| Supply chain | 0.778 | L2 v0 | order state machine, throughput floor, supplier withdrawal, retail stock balances |
| Power grid | 0.771 | L1 | separate modal models for load and frequency; saturation clamp on renewable share |
| Wildlife | 0.756 | L2 v0, plus L1 for prey at low quota | gated θ-logistic harvest law, predator slew and start-up, equilibrium tails |
| Epidemic | 0.730 | L1, as fallback | SEIRS + vaccination, delayed capacity-limited hospital beds |
| Market | 0.709 | L2 v0 | depth and volume stocks, kinked price-level law, price lead |
| Hospital queue | 0.694 | L2 v1 | mass-balance envelope, post-overload drain, Little's-law wait bounds, capacity bounds |
| Social contagion | 0.692 | L2 v1, as fallback | adoption compartments with two onboarding pipelines and a second bridge-tie stock |

The exact code for each is in [`submission/<system>/predict.py`](submission). Each folder is self-contained, as the rules required, so shared helpers are repeated in every folder.

</details>

<details>
<summary><b>Built or explored, but not shipped</b></summary>
<br>

- **L1 as the base model** for market, traffic, supply chain, reservoir, social contagion, hospital queue and wildlife. It failed the local gate on these (wildlife keeps it only for prey at low hunting quota).
- **A thermostatic-load population model for power grid**, with deadband switching and log-normal time constants fitted by differential evolution ([`src/layers/power_grid_tcl.py`](src/layers/power_grid_tcl.py)). It scored 0.7438 against the incumbent's 0.7553 and was dropped.
- **Planned but never built:** subspace (N4SID) initialization, bilinear $`A(u)`$ dynamics, and residual neural models. No neural network code exists in this repository.
- **17 public A/B candidates that lost**, all listed in [`public_top5/EXPERIMENTS.md`](public_top5/EXPERIMENTS.md).

</details>

<br>

## Results

<img src="assets/figures/score_by_system.png" width="100%" alt="Dumbbell chart of public leaderboard score per system, persistence baseline versus best submitted forecaster. Ad auction 0.471 to 0.899, reservoir 0.347 to 0.883, traffic 0.264 to 0.808, supply chain 0.420 to 0.778, power grid 0.487 to 0.771, wildlife 0.223 to 0.756, epidemic 0.272 to 0.730, market 0.185 to 0.709, hospital queue 0.443 to 0.694, social contagion 0.305 to 0.692. Mean 0.342 to 0.772.">

The baseline is **persistence**: repeat the first reading for all 4,000 steps. It is what the organizers' starter kit falls back to without a model. Six of the ten systems more than doubled their baseline score. The smallest relative gains were power grid (+58%) and hospital queue (+57%), which had the highest baselines.

<img src="assets/figures/score_progression.png" width="100%" alt="Step chart of mean public score, best so far, over 26 scored uploads from September 24 to 29, 2026: persistence 0.342, ridge filter bank 0.591, modal state-space 0.627, mechanistic layers 0.722, targeted refinements 0.772.">

<img src="assets/figures/gain_by_stage.png" width="100%" alt="Stacked horizontal bars showing, per system, the gain over persistence contributed by each stage: ridge filter bank, modal state-space, mechanistic layers and targeted refinements.">

The filter bank gave the largest single gain on seven of ten systems. The modal state-space model mattered most for power grid (+0.180) and epidemic (+0.162). Mechanistic layers were decisive for social contagion (+0.226) and epidemic (+0.164), and large for market (+0.168) and reservoir (+0.155). The last stage helped wildlife (+0.152), ad auction (+0.131) and traffic (+0.098) most, through regime-specific laws for predator response, rival bidding pressure and route starvation.

### Held-out forecasts

The leaderboard only reports a number. To see the trajectories, I compare forecasts with the real experiments, using only forecasts that were committed to git **before** the readings they are compared against existed.

<img src="assets/figures/prereg_forecasts.png" width="100%" alt="Ten panels, one per system, comparing noisy simulator readings over a 1,150-step experiment with a forecast committed before the experiment ran. The forecast tracks reservoir level, market price, wildlife prey, hospital queue, traffic speed, ad conversions, epidemic cases and renewable share closely. It underestimates social contagion adopters and badly misses supply-chain retail inventory.">

These are the **first** model (L2 v0), fit only on a 280–350-step pilot and then asked to forecast a 1,150-step run with schedules it had never seen. Its misses show exactly where structure was needed. The forecast barely registers supply chain's retail stock build-up, because a filter bank cannot represent an accumulating stock. That miss led to the stock-flow layers.

<img src="assets/figures/heldout_scores.png" width="100%" alt="Two dumbbell panels of held-out proxy scores per system versus persistence. Left: pre-registered L2 v0 forecasts on the 1,150-step long run, mean 0.717 versus 0.450. Right: sealed forecasts from the September 26 best models on the 120 to 175-step continuation, mean 0.781 versus 0.461.">

<img src="assets/figures/score_vs_horizon.png" width="100%" alt="Per-step proxy score along the 1,150-step long run, averaged over ten systems. The pre-registered forecast stays between about 0.57 and 0.88 and is above persistence (0.38 to 0.55) at every step. It dips during random multi-level inputs and rises during holds and rests.">

Accuracy does not simply decay with the horizon. It tracks the regime: holds and recoveries forecast well, while rapid random switching is hardest, because short-lived transients pile up. The hidden scoring categories (sustained holds, order, recovery spacing, composition) map onto these same regimes.

> **About these numbers:** the proxy score uses the competition formula against *noisy* readings, with $`\sigma`$ set to each observable's spread over the pilot run. The organizer's $`\sigma`$ and noiseless truth are hidden, so proxy scores can be compared with each other but not with the leaderboard.

<br>

## Reproducing the results

```bash
git clone https://github.com/DaniyalMughal1/deepmind-instalily-hackathon.git
cd deepmind-instalily-hackathon
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt        # runtime pins + pytest, httpx, matplotlib
```

| What | Command | Needs |
|---|---|---|
| Unit and integration tests (fake gateway, adjoint gradients, layer parity) | `pytest tests` | nothing |
| Check that `submission/` is byte-identical to what was scored, and run each forecaster for 4,000 steps | `python scripts/verify_submission.py` | nothing |
| Run the grader-equivalent harness on the final forecasters | `cd submission && zip -qr ../final.zip . && cd .. && python build/harness.py final.zip --expect-primary` | [uv](https://docs.astral.sh/uv/), or Docker with `--docker` |
| Rebuild the leaderboard figures | `python scripts/make_figures.py` | nothing |
| Rebuild the forecast figures | `GT_DATA_DIR=/path/to/data python scripts/make_forecast_figures.py` | raw simulator logs (not published) |
| Use a forecaster | `predict(initial, interventions, context)` from `submission/<system>/predict.py` | NumPy, SciPy |

**Results from a clean checkout:** all 39 tests pass. All 10 folder hashes match the ledger. The harness passes all 10 systems: 59 of 59 cases served by the primary model, with a slowest projected time of 13.8 s for 40 episodes against the 1,200 s limit.

**What cannot be reproduced from this repository**

- **Collecting new data.** The research gateway needed participant credentials and closed with the event.
- **Refitting from scratch.** The fitting code is here (`src/l2.py`, `src/l2v1.py`, `src/l1.py`, `src/structure.py`). The raw simulator logs it trains on are not published; see [`docs/DATA.md`](docs/DATA.md).
- **The leaderboard itself.** The 40 hidden episodes per system and the organizer's $`\sigma`$ were never released. The leaderboard scores quoted here are the organizer's numbers, recorded in the ledger at upload time.

<br>

## Repository structure

```
submission/          the 10 final forecasters (byte-identical to the scored uploads)
src/                 research pipeline
├── gw.py            budget-safe gateway client: idempotent keys, write-ahead log, reconciliation
├── schedules.py     experiment designs (pilot, contrasts, long run)
├── l2.py  l2v1.py   ridge filter-bank models
├── l1.py            modal state-space model with exact adjoint gradients
├── structure.py     mechanistic-layer fitting and composition
├── layers/          one file per mechanistic layer
├── gate.py          local promotion gate
└── ledger.py        append-only upload and score ledger
runtime/             forecast runtimes copied into each submission folder
build/               deterministic ZIP builder, ZIP verifier, pinned offline harness
models/              every fitted model, per rung; models/release/ holds the uploaded folders
public_top5/         final-phase experiment log, analysis scripts and tools
systems/             per-system research notes, experiment designs, pre-registered forecasts
approvals/           extension-run designs and sealed forecasts, committed before the steps ran
static/              derived summaries: census, pilot analysis, calibration
subs/ledger.jsonl    every build, upload and public score
tests/               39 tests (pytest)
scripts/             figure generation and submission verification
docs/                data availability and the original research log (plan, runbook, checkpoint)
```

The first 83 commits are the original development history from September 23 to 29, 2026, with organizer materials and raw logs removed (see below).

<br>

## Limitations

- **Public leaderboard only.** Every score here is from the public development phase. The final private-phase results are not recorded in this repository and are not claimed.
- **The last stage was tuned on public feedback.** From September 27, candidates were adopted whenever they beat the best public score, with no margin. Several scalar constants (an admission lag, a queue cap, output offsets) were chosen by public A/B, and 64 of 87 such experiments improved the score. That stage added 0.050 to the public mean. It is the least trustworthy part of the result, because the public episodes were also the selection set.
- **Hand-derived structure.** The mechanistic layers encode laws found by inspecting real runs. They are specific to these simulators and were validated on few held-out runs, because the budget allowed only one long run per system.
- **Duplicated code.** Each submission folder had to be self-contained, so shared runtime code is copied into every `predict.py`.

<br>

## Hackathon & Demo Day

The Google DeepMind × InstaLILY Toronto hackathon ran from September 22 to 30, 2026, as an individual competition. Entries were ranked on the forecasting leaderboard and reviewed by InstaLILY's engineers. This project placed **Top 10** and was **invited to present at the finalist Demo Day** in Toronto on October 2, 2026.

<table>
  <tr>
    <td width="50%"><img src="assets/hackathon-merchandise.jpg" alt="Black event T-shirt printed with 'Toronto Hackathon 26, Google DeepMind × InstaLILY AI' and the tagline 'Build it, Break it, Deploy it', laid out with an InstaLILY notebook, pen and stickers."></td>
    <td width="50%"><img src="assets/demo-day.jpg" alt="An audience seated facing a projected 'Demo Day' title slide at the hackathon's finalist event in Toronto."></td>
  </tr>
  <tr>
    <td><sub>Event shirt and kit. Its black, off-white and orange set the palette for this README.</sub></td>
    <td><sub>The finalist Demo Day in Toronto, October 2, 2026.</sub></td>
  </tr>
</table>

<br>

## Data and materials not included

The challenge kit, the organizers' system documents and the raw simulator logs are left out of this repository. Their redistribution terms were never published. Git history was rewritten so these files never appear in any commit, and personal paths and email addresses were removed. [`docs/DATA.md`](docs/DATA.md) lists exactly what was excluded and how an authorized participant can obtain it.

<sub>Built by Daniyal Mughal during the Google DeepMind × InstaLILY Toronto Hackathon, September 2026. Not affiliated with or endorsed by Google DeepMind or InstaLILY.</sub>
