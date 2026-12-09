"""Joint certificate regression. Uses the PRODUCTION functions from
src/recovery_certificate.py -- no duplicated certificate logic in this file, so
formulation drift between manuscript, generator and test is impossible."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp
from recovery_certificate import lambda_for_scenario, worst_lambda, all_subsets

def test():
    here = os.path.dirname(__file__); d = os.path.join(here, "..", "data")
    f33, _ = load_feeders(d); scen = evcs_scenario(f33)
    B = dict(EVENT)
    try:
        EVENT["n_recovery"] = 12
        base = rp.solve_v3(f33, scen, 1.0, 2, latency=2, arch="A", lex=True, soc_ready=0.9)
        assert base["feasible"]
        pe = base["plan_exact"]
        # bidirectional planner agreement, via the PRODUCTION function
        l60, ws60, _ = worst_lambda(f33, scen, pe, 12, 0.9)
        assert l60 >= 1 - 1e-6, f"must agree with FEASIBLE planner: {l60}"
        EVENT["n_recovery"] = 6
        assert not rp.solve_v3(f33, scen, 1.0, 2, latency=2, arch="A", lex=False,
                               soc_ready=0.9, fix_plan=pe)["feasible"]
        l30, ws30, per = worst_lambda(f33, scen, pe, 6, 0.9)
        assert l30 < 1, f"must agree with INFEASIBLE planner: {l30}"
        assert len(per) == len(all_subsets(scen, 2)), "all scenarios must be evaluated"
        # single-scenario production function must reproduce the worst value
        lw, st = lambda_for_scenario(f33, scen, pe, ws30, 6, 0.9)
        assert st == "Optimal" and abs(lw - l30) < 1e-6
        # PHASE-ISOLATED ablation, via the production function
        abl = {}
        for nm, rx, kw in (("zero_backlog", None, {"no_backlog": True}),
                           ("voltage", None, {"voltage_relax": 0.10}),
                           ("substation", {"substation": 10.0}, {}),
                           ("recovery_pch", None, {"pch_recovery_multiplier": 10.0}),
                           ("branch_event", None, {"branch_event_multiplier": 10.0}),
                           ("branch_recovery", None, {"branch_recovery_multiplier": 10.0})):
            w, _, _ = worst_lambda(f33, scen, pe, 6, 0.9, relax=rx, **kw)
            abl[nm] = w
        for k in ("zero_backlog", "voltage", "substation", "recovery_pch"):
            assert abs(abl[k] - l30) < 1e-4, f"{k} must be nonbinding: {abl[k]} vs {l30}"
        # COUPLED mechanism: BOTH phases cross 1 -> recovery-only wording is forbidden
        assert abl["branch_event"] >= 1 - 1e-6 and abl["branch_recovery"] >= 1 - 1e-6, \
            "both phase relaxations must cross 1 (coupled mechanism)"
    finally:
        for k in B: EVENT[k] = B[k]
    print(f"RECOVERY CERTIFICATE PASS (production functions): planner agreement both ways "
          f"(60min {l60:.4f}>=1, 30min {l30:.4f}<1); phase-isolated ablation shows COUPLED "
          f"event/recovery thermal (event {abl['branch_event']:.4f}, recovery "
          f"{abl['branch_recovery']:.4f}); backlog/voltage/substation/recovery-pch nonbinding")

if __name__ == "__main__": test()
