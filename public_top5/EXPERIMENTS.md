# PUBLIC_TOP5_PUSH experiment ledger

Base = public-max per system at upload time (public_top5/state.json; no margin). Δ = new − base.

| Round | System | Change | Base | New | Δ | Δ% | Verdict | Receipt | Next |
|---|---|---|---|---|---|---|---|---|---|
| R1 | ad_auction | win_rate floor 0.10 when 0.75<=bid<=1.25 (W1 collapse regime); tiny exposure 0.3% rows | 0.7685 | 0.7685 | +0.0000 | +0.00% | TIE (0.3% rows; no signal) | 2039 | skip (saturated) |
| R1 | epidemic | hospital delay d 7->8 (W1 best +1; E103L best +4) | 0.7257 | 0.7266 | +0.0009 | +0.12% | WIN | 2040 | R2: d=10 |
| R1 | hospital_queue | st4 + queue/wait x(1-0.45*(0.4-dg)/0.3) at dg<0.4 | 0.6692 | 0.6763 | +0.0071 | +1.06% | WIN | 2041 | R2: c=0.65 |
| R1 | market | price +2.0 (all models under by 5-8 locally) | 0.6900 | 0.6942 | +0.0042 | +0.61% | WIN | 2042 | R2: b=+4 (0/2/4 bracket) |
| R1 | power_grid | renewable_share <= 0.16+0.36*ic (W2 fit); 2.6% rows | 0.7553 | 0.7561 | +0.0008 | +0.11% | WIN | 2043 | R2: a=0.12 |
| R1 | reservoir | quality intercept -0.003 (W1 quality bias -0.016) | 0.8776 | 0.8784 | +0.0008 | +0.09% | WIN | 2044 | R2: -0.006 |
| R1 | supply_chain | inventory_retail x0.85 (W1 retail bias +67) | 0.7402 | 0.7412 | +0.0010 | +0.14% | WIN | 2045 | R2: x0.70 |
| R1 | traffic | st4 + speed floor 20 on both speeds (flows untouched) | 0.7094 | 0.7017 | -0.0077 | -1.09% | LOSS (reject speed floor) | 2046 | R2: st7 V0 from st4 base (restore ZIP ready) |
| R1 | wildlife | WL-GATED quota-harvest prey law q>=5 (S1 +.029, W1 +.145/+.206) | 0.6044 | 0.6488 | +0.0444 | +7.35% | WIN | 2047 | R2: + l1v0 prey on all q<5 rows |
| R2 | epidemic | st3 hospital delay d=10 (R1 d=8 +0.0009) | 0.7266 | 0.7256 | -0.0010 | -0.14% | LOSS d=10; vertex d~8.5, d=9 predicted ~tie | 2187 |  |
| R2 | hospital_queue | st4 + dg<0.4 queue/wait scale c=0.65 (R1 c=0.45) | 0.6763 | 0.6716 | -0.0047 | -0.69% | LOSS c=0.65 overshoots; vertex c~0.36 (+0.0005) | 2188 |  |
| R2 | market | st6 price +4.0 (R1 +2 gave +0.0042) | 0.6942 | 0.6882 | -0.0060 | -0.86% | LOSS +4 overshoots; 0/2/4 vertex b~1.8 (+0.00004) -> price bias saturated | 2189 |  |
| R2 | power_grid | st2 renewable cap a=0.12,k=0.36 (R1 a=0.16 +0.0008) | 0.7561 | 0.7576 | +0.0015 | +0.20% | WIN | 2190 |  |
| R2 | reservoir | st1 quality intercept -0.006 (R1 -0.003 +0.0008) | 0.8784 | 0.8701 | -0.0083 | -0.94% | LOSS -0.006 steep; vertex ~-0.0018 | 2191 |  |
| R2 | supply_chain | st2 retail x0.70 (R1 x0.85 +0.0010) | 0.7412 | 0.7422 | +0.0010 | +0.13% | WIN | 2192 |  |
| R2 | traffic | st7 V0 (tdf_v3; flows only; parity 60/60) on st4 base | 0.7094 | 0.7201 | +0.0107 | +1.51% | WIN st7 V0 flows (+0.0107 vs st4); speeds untouched -> next speed law | 2193 |  |
| R2 | wildlife | R1 WL-GATED + l1v0 prey on ALL q<5 rows (w=1); local q<5 prey .795->.863 | 0.6488 | 0.6749 | +0.0261 | +4.02% | WIN l1v0 prey on q<5 (+0.0261); local predicted ~+0.023 | 2194 |  |
| R3 | ad_auction | st3 + budget-pacing throttle on win_rate (win*f^0.6); spend/conversions unchanged (exp +0.0022 [-0.001,+0.007]) | 0.7685 | 0.7772 | +0.0087 | +1.13% | WIN pacing throttle g=0.6 +0.0087 (exp +0.0022): try g=1.0 | 2217 | WIN: g=0.9/1.0; TIE: conversions mechanism; LOSS: restore st3 |
| R3 | epidemic | R1 (d=8) + waiting-list drain 0.05/step for referrals over bed cap (epidemic_seirs_hv2) (exp +0.0013 [+0.0004,+0.003]) | 0.7266 | 0.7286 | +0.0020 | +0.28% | WIN waiting-list drain +0.0020 (exp +0.0013) | 2218 | WIN: + early_lag5 (restore-safe alt); LOSS: early_lag5 |
| R3 | hospital_queue | st4 + dglevel saturated-level law at dg<0.4 (replaces R1 c=0.45 scale; W2-confirmed level) (exp +0.0013 [-0.002,+0.003]) | 0.6763 | 0.6790 | +0.0027 | +0.40% | WIN dglevel law +0.0027 (exp +0.0013) | 2219 | WIN: blend/shape; LOSS: c036 vertex (restore-safe) or blend50 |
| R3 | market | R1 + depth exponential-saturation tax law (market_depth_expsat); price/volume unchanged (exp +0.004 [-0.001,+0.009]) | 0.6942 | 0.6991 | +0.0049 | +0.71% | WIN depth expsat +0.0049 (exp +0.004) | 2220 | WIN: stack price_y0anchor; LOSS: price_y0anchor restore-safe |
| R3 | power_grid | R2 + renewable cap a=0.10 gated to reserve_dispatch>=0.5 (dispatch 0 keeps a=0.12) (exp +0.0006 [-0.0002,+0.0014]) | 0.7576 | 0.7585 | +0.0009 | +0.12% | WIN gated cap a=0.10 +0.0009 (exp +0.0006) | 2221 | WIN: gated a=0.08 (built); FLAT: dispatch-0 a=0.16 gate; LOSS: restore R2 |
| R3 | reservoir | R1 (quality -0.003) + at-cap level lifted +3.4 to observed crest (exp +0.0012 [+0.0001,+0.0025]) | 0.8784 | 0.8798 | +0.0014 | +0.16% | WIN at-cap crest +0.0014 (exp +0.0012) | 2222 | WIN: + q_vertex; FLAT: + q_vertex; LOSS: q_vertex alone |
| R3 | social_contagion | st3 + bridge-tie stock also recruits community a (soc_tie_compartments, lambda 0.6) (exp +0.004 [-0.004,+0.014]) | 0.6771 | 0.6767 | -0.0004 | -0.06% | LOSS tie-recruits-a lambda 0.6 -0.0004 (exp +0.004) | 2223 | WIN: lambda 1.0 (built); LOSS: restore st3, maybe lambda 0.3 |
| R3 | supply_chain | R2 + fixed-time clearing after last order (order0 MULT 1.5->0, shipments 0 after 62 recv steps) (exp +0.003 [-0.0005,+0.0055]) | 0.7422 | 0.7498 | +0.0076 | +1.02% | WIN fixed clearing +0.0076 (exp +0.003) | 2224 | WIN: + retail x0.55; LOSS: drain_mult0 / retail x0.55 |
| R3 | traffic | R2 st7 + TR-S1 load-keyed speed law (sealed FIT_DEPLOY, K=25) + 60-step overload-recency guard; speeds only (exp +0.008 [-0.001,+0.015]) | 0.7201 | 0.7338 | +0.0137 | +1.90% | WIN TR-S1 speeds +0.0137 (exp +0.008): widen speed coverage | 2225 | WIN>=.004: K=15 (built); small: q2max=13 mask; LOSS: restore R2 |
| R3 | wildlife | R2 + wl_pred_law: mechanistic predator law t>=100 (corridor EMAs + lagged prey starvation); prey unchanged (exp +0.015 [-0.004,+0.035]) | 0.6749 | 0.7342 | +0.0593 | +8.79% | WIN predator law +0.0593 (exp +0.015): public predator sigma small; predators are the big lever | 2226 | WIN: start-up y0 term / law variants; LOSS: restore R2, predators need other root |
| R4 | ad_auction | R3 + ad_conv_funnel: per-bin purchase funnel on final spend (conversions only) (exp +0.015 [-0.006,+0.035]) | 0.7772 | 0.8398 | +0.0626 | +8.05% | WIN conversion funnel +0.0626 (exp +0.015) | 2881 | then win rival pressure |
| R4 | epidemic | R3 + admission lag 5 at reset ramping to d=8 over 100 steps (hv2 knobs) (exp +0.0012 [+0.0003,+0.0025]) | 0.7286 | 0.7295 | +0.0009 | +0.12% | WIN early admission lag +0.0009 (exp +0.0012) | 2882 | then S0 keyed to initial cases |
| R4 | hospital_queue | R3 + hq_dcap_r4: discharges <= 1.1 x service capacity where queue >= 60 (exp +0.004 [-0.002,+0.01]) | 0.6790 | 0.6842 | +0.0052 | +0.77% | WIN discharge capacity cap +0.0052 (exp +0.004) | 2883 | then s5ext / fillenv |
| R4 | market | R3 + market_price_irdom: interest-dominant single-control states priced at interest load (price, volume) (exp +0.0028 [-0.0015,+0.009]) | 0.6991 | 0.7030 | +0.0039 | +0.56% | WIN interest-dominant pricing +0.0039 (exp +0.0028) | 2884 | then + price anchor (y0) |
| R4 | power_grid | R3 + pg_load_pd: load re-forecast by a price/dispatch demand law (modal output-error, clipped to st2 envelope) (exp +0.0025 [-0.002,+0.008]) | 0.7585 | 0.7678 | +0.0093 | +1.23% | WIN demand-law load +0.0093 (exp +0.0025) | 2885 | LOSS: restore R3; then cap a=0.08 / dispatch-0 a=0.16 |
| R4 | reservoir | R3 + res_qaer: quality -= 0.04*max(0,0.4-EMA60(aeration)) (exp +0.004 [-0.011,+0.016]) | 0.8798 | 0.8793 | -0.0005 | -0.06% | LOSS low-aeration quality g0.04 -0.0005 (exp +0.004): public low-aeration effect small (~0.02-0.03) | 2886 | WIN: + intercept re-centre; LOSS: q_vertex |
| R4 | social_contagion | RESTORE st3 (byte copy of best_public; R3 tie-a lost -0.0004) (exp +0.0004 vs latest, 0 vs best) | 0.6771 | 0.6771 | +0.0000 | +0.00% | TIE restore st3 (byte-identical) | 2887 | look for a new mechanism |
| R4 | supply_chain | R3 + sc_ship_tput: shipments floor min(55*recv, 30*prod, 25) after 4-step conveyor dead time (exp +0.009 [-0.002,+0.02]) | 0.7498 | 0.7693 | +0.0195 | +2.60% | WIN shipments throughput floor +0.0195 (exp +0.009) | 2888 | then supplier drain law / retail x0.55 |
| R4 | traffic | R3 + traffic_recovery_cycle: deterministic empty-network pulse/drain recovery (flows+speeds) (exp +0.008 [-0.002,+0.018]) | 0.7338 | 0.7333 | -0.0005 | -0.07% | LOSS recovery cycle -0.0005 (exp +0.008) | 2889 | then route-starve / hold-relax / K=15 |
| R4 | wildlife | R3 + wl_pred_su predator start-up: (y0-2.23) x two-pool decay (8.3/33 steps) tapered to t=150 (exp +0.0042 [+0.0015,+0.007]) | 0.7342 | 0.7378 | +0.0036 | +0.49% | WIN predator start-up +0.0036 (exp +0.0042) | 2890 | then pred_law2 (retuned EMAs) or prey_noknife |

Public-max mean: **0.75221**. Mean of latest uploads (what the leaderboard shows): **0.75211**.
