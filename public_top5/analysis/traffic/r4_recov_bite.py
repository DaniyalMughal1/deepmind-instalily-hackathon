"""Bite + scenario numbers of traffic_recovery_cycle on test-like 4,000-step schedules (category_mimic x4 + runner):
written fractions, mean |new - base|, sys-equivalent gain under 'truth = new + local residual' (r4_relax_bite.bite),
and under pessimistic truth hypotheses (midpoint, 0.25 new + 0.75 base, base) via r4_scen.scen."""
import sys
sys.path.insert(0, 'public_top5/analysis/traffic')
from r4_relax_bite import bite  # noqa: E402
from r4_scen import scen, HYPS  # noqa: E402
from r4_recov_lab import recov  # noqa: E402

if __name__ == '__main__':
    from r4_recov_build import CANDS
    fn = recov(**CANDS['r4_recov'])
    bite(fn, 'recovery cycle (r4_recov config)')
    H = {k: HYPS[k] for k in ('truth=new', 'truth=new, flows*0.8', 'truth=new+/-3 (speed) +/-2 (flow)', 'truth=midpoint(new,base)', 'truth=0.25 new + 0.75 base', 'truth=base')}
    scen(fn, 'recovery cycle', H)
