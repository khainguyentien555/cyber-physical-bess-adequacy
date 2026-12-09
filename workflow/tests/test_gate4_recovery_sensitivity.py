"""Gate 4: recovery/readiness sensitivity findings, locked as regression anchors.
1. Gamma-invariance: co-located distributed BESS sizing is IDENTICAL across
   Gamma=1..4 (all clusters) because each site corrects only its own local
   voltage drop, decoupled from other clusters' disturbances (topology-specific
   to this build-out where clusters sit on largely separate laterals).
2. Recovery-window x readiness interaction: s_ready=0.9 is INFEASIBLE at the
   base 30-min recovery window but FEASIBLE (same installed energy) at 60min+
   - a genuine recharge-time-limited (not capacity-limited) regime.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    BASE=dict(EVENT)
    try:
        # Gamma-invariance (1 through 4, the full cluster count)
        plans=[]
        for G in (1,2,3,4):
            r=rp.solve_v3(f33,scen,1.0,G,latency=2,arch="A",lex=False,soc_ready=0.2)
            assert r["feasible"]
            plans.append((round(sum(r["plan"]["Pbar"].values()),4), round(sum(r["plan"]["Ebar"].values()),4)))
        assert len(set(plans))==1, f"expected Gamma-invariant plan, got {plans}"

        # recovery-window x readiness interaction
        EVENT["n_recovery"]=6   # 30 min base
        r30=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.9)
        assert not r30["feasible"], "s_ready=0.9 at 30min recovery should be INFEASIBLE"
        EVENT["n_recovery"]=12  # 60 min
        r60=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.9)
        assert r60["feasible"], "s_ready=0.9 at 60min recovery should be FEASIBLE"
    finally:
        for k in BASE: EVENT[k]=BASE[k]
    print("GATE4 PASS: Gamma-invariant sizing (co-located decoupling) confirmed 1-4; "
          "s_ready=0.9 infeasible@30min -> feasible@60min (recharge-time-limited regime)")

if __name__=="__main__": test()
