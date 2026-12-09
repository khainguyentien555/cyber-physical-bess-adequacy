"""Gate 4 repair: (a) fix_plan must be self-consistent - replaying an optimizer's
own plan at its own Gamma MUST be feasible (guards the 4dp-rounding bug that
produced spurious OOS infeasibility); (b) first-stage plan identical Gamma=1..4;
(c) Gamma=2 plan replays FEASIBLE under Gamma=3 and 4."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    plans={}
    for G in (1,2,3,4):
        r=rp.solve_v3(f33,scen,1.0,G,latency=2,arch="A",lex=False,soc_ready=0.2)
        assert r["feasible"]
        p=dict(r["plan_exact"]); plans[G]=json.dumps(
            {k:{str(kk):vv for kk,vv in v.items()} for k,v in p.items()}, sort_keys=True)
    assert plans[1]==plans[2]==plans[3]==plans[4], "first-stage plan must be identical Gamma=1..4"
    # SELF-CONSISTENCY: replaying own plan at own Gamma must be feasible
    r2=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2)
    self_replay=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",fix_plan=r2["plan_exact"],lex=False,soc_ready=0.2)
    assert self_replay["feasible"], "SELF-REPLAY of own plan_exact must be feasible"
    for G in (3,4):
        rr=rp.solve_v3(f33,scen,1.0,G,latency=2,arch="A",fix_plan=r2["plan_exact"],lex=False,soc_ready=0.2)
        assert rr["feasible"], f"Gamma=2 plan must replay FEASIBLE at Gamma={G} given identical first stage"
    print("GAMMA CONSISTENCY PASS: plan identical G=1..4, self-replay feasible, "
          "G=2 plan feasible under G=3 and G=4 (contradiction resolved via fix_plan bugfix)")

if __name__=="__main__": test()
