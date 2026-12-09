"""Gate 9: the PHYSICAL adequacy envelope must be invariant to the cost model,
while the economic switching latency may move. Verifies that sourced NREL/CRF
coefficients reproduce the provisional-cost plan, and that BESS power is
identical across all cost cases."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

SOURCED = {"bess_power_kUSD_per_MW_yr": 45.84, "bess_energy_kUSD_per_MWh_yr": 23.22,
           "bess_site_kUSD_yr": 5.0, "curt_kUSD_per_MW_yr": 8.0}

def test():
    here = os.path.dirname(__file__); d = os.path.join(here, "..", "data")
    f33, _ = load_feeders(d); scen = evcs_scenario(f33)
    PROV = dict(rp.COST)
    try:
        p_prov = sum(rp.solve_v3(f33, scen, 1.0, 2, latency=2, arch="A", lex=False,
                                 soc_ready=0.2)["plan_exact"]["Pbar"].values())
        for k, v in SOURCED.items(): rp.COST[k] = v
        p_src = sum(rp.solve_v3(f33, scen, 1.0, 2, latency=2, arch="A", lex=False,
                                soc_ready=0.2)["plan_exact"]["Pbar"].values())
        assert abs(p_prov - p_src) < 1e-6, f"BESS power changed with cost model: {p_prov} vs {p_src}"
        # power invariant under +/- multipliers too
        for mult in ({"curt_kUSD_per_MW_yr": 4.0}, {"bess_power_kUSD_per_MW_yr": 0.5}):
            for k, v in SOURCED.items(): rp.COST[k] = v
            for k, m in mult.items(): rp.COST[k] = SOURCED[k]*m
            p = sum(rp.solve_v3(f33, scen, 1.0, 2, latency=2, arch="A", lex=False,
                                soc_ready=0.2)["plan_exact"]["Pbar"].values())
            assert abs(p - p_prov) < 1e-6, f"BESS power moved under {mult}: {p}"
    finally:
        rp.COST = dict(PROV)
    # sourced coefficients must match the documented CRF derivation
    r, n = 0.05, 15
    crf = r*(1+r)**n/((1+r)**n - 1)
    assert abs(crf - 0.09634) < 1e-4
    assert abs((372*1000*crf/1000 + 10.0) - 45.84) < 0.05, "power coefficient derivation drift"
    assert abs((241*1000*crf/1000) - 23.22) < 0.05, "energy coefficient derivation drift"
    print(f"GATE9 COST INVARIANCE PASS: BESS power {p_prov:.3f} MW identical under provisional, "
          f"sourced NREL/CRF and +/- multipliers; CRF derivation reproduces 45.84 / 23.22 k$")

if __name__ == "__main__": test()
