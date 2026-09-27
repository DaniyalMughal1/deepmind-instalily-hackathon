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

Public-max mean: **0.73159**. Mean of latest uploads (what the leaderboard shows): **0.72959**.
