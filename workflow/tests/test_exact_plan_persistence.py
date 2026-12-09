"""Exact-plan persistence: solve_v3 returns plan_exact (unrounded) and
plan_display (rounded); replay with plan_exact is feasible, replay with the
rounded display plan is not (proving rounding was the sole bug cause).
Gamma invariance holds bitwise at full precision."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    r=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2)
    assert "plan_exact" in r and "plan_display" in r
    # exactness: at least one value must differ from its rounded form
    assert any(abs(v-round(v,4))>0 for v in r["plan_exact"]["Pbar"].values()), \
        "plan_exact appears already rounded"
    # exact replay feasible at own and larger Gamma
    for G in (2,3,4):
        rr=rp.solve_v3(f33,scen,1.0,G,latency=2,arch="A",fix_plan=r["plan_exact"],
                       lex=False,soc_ready=0.2)
        assert rr["feasible"], f"exact replay must be feasible at Gamma={G}"
    # rounded replay must fail (root-cause control)
    rd=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",fix_plan=r["plan_display"],
                   lex=False,soc_ready=0.2)
    assert not rd["feasible"], "rounded-plan replay should fail - confirms rounding root cause"
    # bitwise Gamma invariance at full precision
    ex={}
    for G in (1,2,3,4):
        ex[G]=rp.solve_v3(f33,scen,1.0,G,latency=2,arch="A",lex=False,soc_ready=0.2)["plan_exact"]
    for G in (1,3,4):
        for key in ("Pbar","Ebar","Cc"):
            for k in set(list(ex[2][key])+list(ex[G][key])):
                assert ex[2][key].get(k,0.0)==ex[G][key].get(k,0.0), \
                    f"Gamma invariance broken at full precision: {key}[{k}] G=2 vs G={G}"
    print("EXACT PLAN PERSISTENCE PASS: plan_exact replay feasible G=2,3,4; rounded replay fails; "
          "Gamma invariance bitwise-exact at full precision")

if __name__=="__main__": test()
