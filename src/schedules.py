"""Schedule generators. Day 1: the fixed-length pilot (plan §5). Later: contrasts, long run, test-mimic.

All schedules are plain lists of action dicts with every control inside its bounds.
"""
import numpy as np

from kitmeta import load

# Pilot segment lengths (r, p, r) per prior scale class -- plan §5 table.
PILOT_SEGMENTS = {"FAST": (80, 60, 80), "MEDIUM": (100, 60, 120), "SLOW": (200, 60, 90)}
# Systems whose hidden reset state is (probably) fixed: y0 re-rolling is pointless there (plan F3).
FIXED_STATE = {"traffic", "ad_auction", "market", "power_grid"}


def clip(meta, action):
    return {c: float(min(hi, max(lo, action[c]))) for c, (lo, hi) in meta["bounds"].items()}


def toward_p(meta, lam):
    """r + lam * (p - r), lam scalar or per-control dict; clipped to bounds."""
    r, p = meta["r"], meta["p"]
    lamd = lam if isinstance(lam, dict) else {c: lam for c in r}
    return clip(meta, {c: r[c] + lamd[c] * (p[c] - r[c]) for c in r})


def pilot(system, klass=None, meta=None):
    meta = meta or load()[system]
    klass = klass or meta["prior_class"]
    a, b, c = PILOT_SEGMENTS[klass]
    r, p = clip(meta, meta["r"]), toward_p(meta, 1.0)
    return [dict(r) for _ in range(a)] + [dict(p) for _ in range(b)] + [dict(r) for _ in range(c)]


def reroll_target(system, census_summary, key_observables=None, width=0.5):
    """Target the census median on the key observables (all observables if not yet known).

    Returns {obs: (center, scale)} or None for fixed-state systems / no census yet.
    """
    if system in FIXED_STATE or system not in census_summary:
        return None
    stats = census_summary[system]["stats"]
    keys = key_observables or list(stats)
    target = {}
    for o in keys:
        st = stats[o]
        scale = st["robust_sd"] if st["robust_sd"] > 0 else st["sd"]
        if scale > 0:
            target[o] = (st["quantiles"]["median"], scale / width)
    return target or None


def random_piecewise(meta, n, rng, hold=(5, 150)):
    """APRBS-style fallback generator (log-uniform holds; r/p family, interior, corners)."""
    out, t = [], 0
    controls = list(meta["bounds"])
    while t < n:
        h = int(np.exp(rng.uniform(np.log(hold[0]), np.log(hold[1]))))
        u = rng.random()
        if u < 0.4:
            action = toward_p(meta, {c: (0.0 if rng.random() < 0.5 else rng.uniform(0.7, 1.0)) for c in controls})
        elif u < 0.85:
            action = {c: float(rng.uniform(*meta["bounds"][c])) for c in controls}
        else:
            action = {c: float(meta["bounds"][c][rng.integers(0, 2)]) for c in controls}
        out.extend([dict(action)] * min(h, n - t))
        t += h
    return out


# ----------------------------------------------------------------------------------------------------
# Phase P2/P3 generators (plan §5 SLOW template + §8 contrast menu). Pure functions of (meta, rng).
# ----------------------------------------------------------------------------------------------------
ARM_LEN = 75              # SLOW template: each contrast = 2 arms x 75 = 150 steps
LONG_RUN_LEN = 1150       # SLOW template long run
TWIN_HEAD = 120           # long-run head replays the pilot's first 120 actions (y0 memory / determinism)
LONG_HOLD = 300           # >= 1 hold of 300-500 at an interior point
R_ANCHOR = 60
LADDER_PULSE = 20
LADDER_RESTS = (3, 8, 20, 45, 100)   # shuffled; subset of the plan's {3,8,20,45,100,150}
OAT_DWELL = 15


def act(meta, **override):
    a = dict(meta["r"])
    a.update(override)
    return clip(meta, a)


def seq(*blocks):
    out = []
    for action, k in blocks:
        out.extend(dict(action) for _ in range(k))
    return out


def contrasts(system, meta):
    """Two brief-named (or plan §8 top-2) contrasts per system. Each: arms of exactly ARM_LEN steps,
    except ad_auction C2 which is one 150-step up/down sweep run."""
    r, P = act(meta), toward_p(meta, 1.0)
    A = lambda **o: act(meta, **o)  # noqa: E731
    C = {}
    if system == "epidemic":
        mask, close = A(mask_mandate=1.0), A(school_closure=1.0)
        V, R = A(vaccination_rate=0.003), A(mask_mandate=1.0, school_closure=1.0)
        C["C1"] = dict(name="masks only vs closure only (matched y0 and timing)",
                       arms={"A": seq((r, 10), (mask, 30), (r, 35)), "B": seq((r, 10), (close, 30), (r, 35))},
                       tests="A behavior memory (mask response slower than incubation lag, post-release undershoot); "
                             "closure redistributes contacts (hospital/case ratio higher under closure); C gathering rebound after closure")
        C["C2"] = dict(name="vaccination before vs after a restriction pulse",
                       arms={"A": seq((r, 5), (V, 20), (R, 20), (r, 30)), "B": seq((r, 5), (R, 20), (V, 20), (r, 30))},
                       tests="B developing immunity (vaccination effect lagged and continuing); clinic availability falls with hospital load")
    elif system == "market":
        I, T = A(interest_rate=0.1), A(transaction_tax=0.05)
        C["C1"] = dict(name="short vs long rest between two identical pulses",
                       arms={"A": seq((r, 10), (P, 15), (r, 5), (P, 15), (r, 30)),
                             "B": seq((r, 10), (P, 15), (r, 25), (P, 15), (r, 10))},
                       tests="A settlement funding lock (depth dip compounds only when rest < settlement lag)")
        C["C2"] = dict(name="interest-then-tax vs tax-then-interest",
                       arms={"A": seq((r, 10), (I, 20), (T, 20), (r, 25)), "B": seq((r, 10), (T, 20), (I, 20), (r, 25))},
                       tests="B adverse-move risk-capacity loss (persistent depth difference after the swap); "
                             "C performance chasing (price overshoot/ringing); single-control gains + additivity")
    elif system == "traffic":
        stop = {"ramp_metering": meta["r"]["ramp_metering"], "toll": meta["r"]["toll"]}   # r admits no flow (pilot)
        clr = act(meta, **{**P, **stop, "clearance_effort": 1.0})
        rev = act(meta, **{**P, **stop, "signal_timing": 0.85, "clearance_effort": 0.0})
        C["C1"] = dict(name="clearance vs signal reversal after stopping arrivals",
                       arms={"A": seq((P, 25), (clr, 50)), "B": seq((P, 25), (rev, 50))},
                       tests="C persistent spillback fronts (slow drain + capacity drop); B crew switching cost on clearance 0->1; "
                             "cross-route blocking topology")
        C["C2"] = dict(name="toll vs ramp preparation before the same stress probe",
                       arms={"A": seq((r, 10), (A(toll=0.0), 30), (P, 20), (r, 15)),
                             "B": seq((r, 10), (A(ramp_metering=1.0), 30), (P, 20), (r, 15))},
                       tests="control semantics (which of toll/ramp admits demand, vehicle mix); "
                             "A route learning (probe response depends on preparation)")
    elif system == "power_grid":
        PP = A(price_signal=0.0)
        D, N, Ch = A(reserve_dispatch=150.0, charging_allowance=0.0), A(reserve_dispatch=0.0, charging_allowance=0.0), r
        C["C1"] = dict(name="long vs short price pulse",
                       arms={"A": seq((r, 10), (PP, 40), (r, 25)), "B": seq((r, 10), (PP, 10), (r, 55))},
                       tests="A thermostatic-load synchronization (rebound amplitude/phase depends on pulse length)")
        C["C2"] = dict(name="second dispatch with vs without charging in between",
                       arms={"A": seq((D, 30), (N, 15), (D, 30)), "B": seq((D, 30), (Ch, 15), (D, 30))},
                       tests="B reserve depletion + shared charging (second dispatch weaker without recharge; charging draw in load)")
    elif system == "supply_chain":
        L, O, OL = A(lead_time_buy=0.2), A(order_quantity=80.0), A(order_quantity=80.0, lead_time_buy=0.2)
        H, Lo = A(order_quantity=40.0, production_effort=1.5), A(order_quantity=40.0, production_effort=0.5)
        C["C1"] = dict(name="rush before vs after dispatch (equal orders)",
                       arms={"A": seq((r, 5), (L, 10), (OL, 20), (r, 40)), "B": seq((r, 5), (O, 10), (OL, 10), (L, 10), (r, 40))},
                       tests="A congested transport + rework (second arrival wave, overflow); rush semantics; conveyor commitments retained")
        C["C2"] = dict(name="equal orders, opposite production sequences",
                       arms={"A": seq((r, 5), (H, 25), (Lo, 25), (r, 20)), "B": seq((r, 5), (Lo, 25), (H, 25), (r, 20))},
                       tests="C adaptive production commitments (lagged/persistent inflow); B heat/wear after production 1.5")
    elif system == "wildlife":
        HL, L0, H1 = A(hunting_quota=7.0, habitat_protection=0.1), A(habitat_protection=0.1), A(hunting_quota=7.0)
        C["C1"] = dict(name="harvest before vs after protection (equal harvest)",
                       arms={"A": seq((r, 5), (HL, 25), (r, 25), (r, 20)), "B": seq((r, 5), (L0, 25), (H1, 25), (r, 20))},
                       tests="A shared food renewal (rebound overshoot depends on harvest timing vs protection)")
        C["C2"] = dict(name="habitat recovery with corridor closed vs open",
                       arms={"A": seq((r, 5), (L0, 20), (r, 50)), "B": seq((r, 5), (L0, 20), (A(corridor_access=1.0), 50))},
                       tests="C settlement competition (open corridor loses total animals); migration/transit lag")
    elif system == "reservoir":
        Ir, Rl = A(irrigation_allocation=8.0), A(release_rate=10.0)
        U = A(aeration=0.0)
        F = A(withdrawal_depth=1.0, release_rate=12.0, aeration=0.0)
        C["C1"] = dict(name="equal-volume irrigation-only vs release-only",
                       arms={"A": seq((r, 10), (Ir, 30), (r, 35)), "B": seq((r, 10), (Rl, 30), (r, 35))},
                       tests="A groundwater return vs B irrigated-land return (delayed excess inflow + quality dip after irrigation only)")
        C["C2"] = dict(name="deep flush then aerate vs aerate then deep flush (after unaerated hold)",
                       arms={"A": seq((U, 25), (F, 20), (r, 20), (r, 10)), "B": seq((U, 25), (r, 20), (F, 20), (r, 10))},
                       tests="C deposited-material remobilization (quality order effect; aeration dilutes vs remobilizes)")
    elif system == "ad_auction":
        Bd = act(meta, bid=3.5, budget_cap=100.0, targeting_breadth=1.0)
        Nw = act(meta, bid=3.5, budget_cap=100.0, targeting_breadth=0.1)
        S = act(meta, bid=0.0, budget_cap=0.0, targeting_breadth=0.55)
        sweep = seq(*[(act(meta, bid=b, budget_cap=100.0, targeting_breadth=0.55), 6) for b in (0, 1, 2, 3, 4, 5, 4, 3, 2, 1, 0)],
                    *[(act(meta, bid=3.0, budget_cap=100.0, targeting_breadth=w), 6) for w in (0.1, 0.33, 0.55, 0.775, 1.0, 0.775, 0.55, 0.33, 0.1)],
                    *[(act(meta, bid=5.0, budget_cap=bc, targeting_breadth=0.55), 6) for bc in (10.0, 40.0, 100.0, 40.0, 10.0)])
        C["C1"] = dict(name="broad-then-narrow vs narrow-then-broad at equal non-binding budget",
                       arms={"A": seq((r, 10), (Bd, 25), (Nw, 25), (S, 15)), "B": seq((r, 10), (Nw, 25), (Bd, 25), (S, 15))},
                       tests="A3 broad-introduction priming (conversions/spend differ by order); A2 exposure fatigue (reach)")
        C["C2"] = dict(name="static up/down sweeps of bid, breadth, budget (one 150-step run)",
                       arms={"S": sweep},
                       tests="static win_rate/spend maps, budget binding surface, segment kinks; A1 rival capital (up/down hysteresis)")
    elif system == "social_contagion":
        Inc, Sd = A(incentive=2.0), A(seeding=9.0)
        Lc, Br = A(seeding=9.0, bridge_outreach=0.0), A(seeding=9.0, bridge_outreach=0.6)
        C["C1"] = dict(name="incentive before vs after recruitment",
                       arms={"A": seq((r, 5), (Inc, 20), (Sd, 20), (r, 30)), "B": seq((r, 5), (Sd, 20), (Inc, 20), (r, 30))},
                       tests="B incentive expectations (undershoot after the offer ends; promise-carrying cohorts)")
        C["C2"] = dict(name="local vs bridge campaign",
                       arms={"A": seq((r, 5), (Lc, 35), (r, 35)), "B": seq((r, 5), (Br, 35), (r, 35))},
                       tests="C cross-community ties (b keeps rising after bridge stops, decaying slowly)")
    elif system == "hospital_queue":
        S = act(meta, staffing=10.0, elective_scheduling=20.0, diagnostic_allocation=0.4, urgent_priority=0.6,
                overtime=0.0, followup_capacity=0.0)
        SO = dict(S, overtime=1.0)
        spaced = [(SO, 4), (S, 4)] * 6
        C["C1"] = dict(name="equal staff-hours, contiguous vs spaced overtime at fixed staffing",
                       arms={"A": seq((S, 15), (SO, 24), (S, 36)), "B": seq((S, 15), *spaced, (S, 12))},
                       tests="A fatigue (contiguous worse, post-overtime hangover) vs B handover/switching (spaced worse)")
        C["C2"] = dict(name="follow-up vs none after the same discharge burst",
                       arms={"A": seq((P, 20), (r, 55)), "B": seq((P, 20), (A(followup_capacity=0.0), 55))},
                       tests="C returning case mix (delayed arrival hump without follow-up)")
    else:
        raise ValueError(system)
    return C


def recovery_ladder(meta, rng):
    lams = [1.0, 0.7] + [{c: float(rng.uniform(0.7, 1.0)) for c in meta["r"]} for _ in range(3)]
    rng.shuffle(lams)
    rests = list(LADDER_RESTS)
    rng.shuffle(rests)
    r = act(meta)
    blocks = []
    for lam, rest in zip(lams, rests):
        blocks += [(toward_p(meta, lam), LADDER_PULSE), (r, rest)]
    return seq(*blocks)


def oat_block(meta, rng):
    r, P = act(meta), toward_p(meta, 1.0)
    controls = [c for c in meta["controls"] if abs(meta["p"][c] - meta["r"][c]) > 1e-12]
    order = list(rng.permutation(controls))
    blocks = []
    for c in order:
        blocks += [(act(meta, **{c: meta["p"][c]}), OAT_DWELL), (r, OAT_DWELL)]
    blocks += [(P, OAT_DWELL), (r, OAT_DWELL)]
    return seq(*blocks), order


def aprbs(meta, n, rng, tau90, seed):
    """Plan §5: holds log-U[max(3, 0.1 tau90), 2 tau90]; levels 40% r/p family, 45% Sobol interior,
    15% corners; each switch changes 1 control (40%), 2 (30%) or all (30%)."""
    from scipy.stats import qmc
    controls = list(meta["bounds"])
    sob = qmc.Sobol(d=len(controls), scramble=True, seed=seed).random(64)
    lo_h, hi_h = max(3.0, 0.1 * tau90), max(6.0, 2.0 * tau90)
    cur, out, k = act(meta), [], 0
    while len(out) < n:
        u = rng.random()
        if u < 0.40:
            target = toward_p(meta, {c: (0.0 if rng.random() < 0.3 else float(rng.uniform(0.7, 1.0))) for c in controls})
        elif u < 0.85:
            target = {c: float(meta["bounds"][c][0] + sob[k % 64][i] * (meta["bounds"][c][1] - meta["bounds"][c][0]))
                      for i, c in enumerate(controls)}
            k += 1
        else:
            target = {c: float(meta["bounds"][c][int(rng.integers(0, 2))]) for c in controls}
        v = rng.random()
        n_change = 1 if v < 0.4 else (2 if v < 0.7 else len(controls))
        change = set(rng.choice(controls, size=min(n_change, len(controls)), replace=False))
        cur = clip(meta, {c: (target[c] if c in change else cur[c]) for c in controls})
        h = int(round(np.exp(rng.uniform(np.log(lo_h), np.log(hi_h)))))
        out.extend(dict(cur) for _ in range(max(1, min(h, n - len(out)))))
    return out[:n]


def long_run(system, meta, pilot_actions, tau90, seed):
    """SLOW-template long run: exactly LONG_RUN_LEN steps, executed in one sitting with no resets."""
    rng = np.random.default_rng(seed)
    r = act(meta)
    sections = []
    head = [dict(a) for a in pilot_actions[:TWIN_HEAD]]
    sections.append(("twin_head", head, "replay pilot's first 120 actions from the opposite-quantile y0: y0 memory time; "
                                        "exact replicate / determinism check if y0 is irrelevant"))
    sections.append(("interior_hold", seq((toward_p(meta, 0.5), LONG_HOLD)),
                     "300-step hold at the corridor midpoint: sustained equilibrium away from r/p, slow drift "
                     "(fatigue/depletion/wear/learning time constants)"))
    sections.append(("r_anchor", seq((r, R_ANCHOR)), "r level after sustained load: stress-history-dependent recovery equilibrium"))
    ladder = recovery_ladder(meta, rng)
    sections.append(("recovery_ladder", ladder, "5 pulses (lam=1.0, 0.7, 3 x U[0.7,1] per control) x 20 with shuffled rests "
                                                "{3,8,20,45,100}: fatigue/depletion vs rest length (recovery category)"))
    oat, order = oat_block(meta, rng)
    sections.append(("oat_block", oat, f"each control alone to p (order {order}) {OAT_DWELL} on/{OAT_DWELL} off, then all: "
                                       "per-control gains, additivity/interaction (composition category), control semantics"))
    used = sum(len(s[1]) for s in sections)
    sections.append(("aprbs", aprbs(meta, LONG_RUN_LEN - used, rng, tau90, seed),
                     "random multilevel steps (r/p family, Sobol interior, corners; 1/2/all controls switch): coverage"))
    actions = [a for _, s, _ in sections for a in s]
    assert len(actions) == LONG_RUN_LEN, (system, len(actions))
    return actions, [(name, len(s), purpose) for name, s, purpose in sections]


def category_mimic(meta, kind, n, rng):
    """4,000-step test-like schedules for the stress suite (no ground truth needed)."""
    r = act(meta)
    controls = list(meta["bounds"])
    rand_level = lambda: {c: float(rng.uniform(*meta["bounds"][c])) for c in controls}  # noqa: E731
    out = []
    if kind == "sustained":
        while len(out) < n:
            level = [r, toward_p(meta, float(rng.uniform(0, 1))), rand_level()][int(rng.integers(0, 3))]
            out += [dict(level)] * int(rng.integers(800, 2000))
    elif kind == "order":
        blocks = [(rand_level(), int(np.exp(rng.uniform(np.log(100), np.log(600))))) for _ in range(3)]
        while len(out) < n:
            for i in rng.permutation(3):
                out += [dict(blocks[i][0])] * blocks[i][1]
            out += [dict(r)] * int(rng.integers(50, 300))
    elif kind == "recovery":
        while len(out) < n:
            out += [dict(toward_p(meta, {c: float(rng.uniform(0.7, 1.0)) for c in controls}))] * int(np.exp(rng.uniform(np.log(10), np.log(150))))
            out += [dict(r)] * int(np.exp(rng.uniform(np.log(20), np.log(600))))
    elif kind == "composition":
        cur = dict(r)
        while len(out) < n:
            change = rng.choice(controls, size=1 if rng.random() < 0.5 else len(controls), replace=False)
            lvl = rand_level()
            cur = {c: (lvl[c] if c in change else cur[c]) for c in controls}
            out += [dict(cur)] * int(np.exp(rng.uniform(np.log(50), np.log(400))))
    return [clip(meta, a) for a in out[:n]]
