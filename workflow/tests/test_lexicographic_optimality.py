"""Gate E: two-pass lexicographic - investment plan invariant to pass-2 tie-breaker."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
from robust_planner_v3 import solve_v3

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    r1=solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False)   # pass-1 only
    r2=solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=True)    # + pass-2 tie-break
    assert abs(r1["cost"]-r2["cost"])<1e-6, f"lex pass-2 changed investment cost: {r1['cost']} vs {r2['cost']}"
    # EXACT first-stage invariance (pass-2 is recourse-only, first stage pinned)
    for key in ("Pbar","Ebar","Cc"):
        keys=set(list(r1["plan_exact"][key])+list(r2["plan_exact"][key]))
        for b in keys:
            a=r1["plan_exact"][key].get(b,0.0); c=r2["plan_exact"][key].get(b,0.0)
            assert abs(a-c)<1e-9, f"pass-2 altered first stage {key}[{b}]: {a} vs {c}"
    e1=sum(r1["plan_exact"]["Ebar"].values()); e2=sum(r2["plan_exact"]["Ebar"].values())
    print(f"LEXICOGRAPHIC PASS: cost invariant ({r1['cost']}), E invariant ({e1:.3f}/{e2:.3f} MWh)")

if __name__=="__main__": test()
