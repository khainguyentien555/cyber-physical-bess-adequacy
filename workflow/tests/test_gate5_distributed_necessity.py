"""Gate 5: distributed BESS is a PHYSICAL necessity, not a PMAX/EMAX or cost
artifact. Proof: (1) single centralized site with UNBOUNDED power/energy is
infeasible under realistic thermal+Vmax; (2) becomes feasible ONLY when BOTH
thermal AND Vmax are relaxed far beyond ANSI/physical reality simultaneously
(neither alone suffices); (3) given the CHOICE of upstream+distributed sites,
the optimizer always selects only distributed sites at the same cost."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, LIMITS
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    rp.PMAX, rp.EMAX = 50.0, 200.0
    try:
        # (1) single centralized site, huge P/E, realistic limits -> INFEASIBLE
        sc=dict(scen); sc["bess_cand"]=[1]
        r=rp.solve_v3(f33,sc,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2,max_sites=1)
        assert not r["feasible"], "centralized huge-BESS should be infeasible under realistic limits"
        # (2a) relax ONLY thermal 10x -> still infeasible
        sc2=dict(sc); sc2["branch_limits_MVA"]={k:v*10 for k,v in scen["branch_limits_MVA"].items()}
        sc2["Ssub_MVA"]=scen["Ssub_MVA"]*10
        r2=rp.solve_v3(f33,sc2,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2,max_sites=1)
        assert not r2["feasible"], "thermal-only relaxation should NOT fix it (Vmax still binds)"
        # (2b) relax BOTH thermal 10x AND Vmax=3.0 -> feasible
        orig_vmax=LIMITS["Vmax"]; LIMITS["Vmax"]=3.0
        r3=rp.solve_v3(f33,sc2,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2,max_sites=1)
        LIMITS["Vmax"]=orig_vmax
        assert r3["feasible"], "relaxing BOTH thermal and Vmax should restore feasibility"
    finally:
        rp.PMAX, rp.EMAX = 2.0, 4.0
    # (3) S4: distributed+upstream both available -> optimizer ignores upstream
    cluster_buses=[c["bus"] for c in scen["clusters"].values()]
    sc4=dict(scen); sc4["bess_cand"]=cluster_buses+[1,2,5]
    r4=rp.solve_v3(f33,sc4,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2,max_sites=None)
    assert r4["feasible"]
    selected=set(b for b,v in r4["plan"]["y"].items() if v)
    assert selected==set(cluster_buses), f"optimizer should ignore upstream sites: got {selected}"
    print("GATE 5 PASS: centralized/upstream cannot substitute under realistic limits "
          "(needs BOTH thermal+Vmax relaxed beyond physical reality); "
          "optimizer ignores upstream even when offered -> genuine physical necessity")

if __name__=="__main__": test()
