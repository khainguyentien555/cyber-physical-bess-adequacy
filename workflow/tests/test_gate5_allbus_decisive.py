"""Gate 5 decisive: EVERY non-slack bus as sole BESS candidate, near-unbounded
PMAX/EMAX, sum(y)<=1. Must be INFEASIBLE on both feeders - the strongest
possible proof that no single location substitutes for distributed BESS."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,f69=load_feeders(d)
    for f in (f33,f69):
        scen=evcs_scenario(f)
        all_buses=[b for b in range(f.n) if b!=f.slack]
        rp.PMAX, rp.EMAX = 100.0, 500.0
        try:
            sc=dict(scen); sc["bess_cand"]=all_buses
            r=rp.solve_v3(f,sc,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2,max_sites=1)
        finally:
            rp.PMAX, rp.EMAX = 2.0, 4.0
        assert not r["feasible"], f"{f.name}: all-bus single-site should be INFEASIBLE, got feasible"
    print("GATE5 ALLBUS DECISIVE PASS: no single bus (of 32/68 tested) substitutes for distributed BESS on either feeder")

if __name__=="__main__": test()
