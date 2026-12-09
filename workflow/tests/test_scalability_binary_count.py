"""Corrected binary-variable counting: PuLP cat='Binary' internally reports as
cat='Integer' with bounds (0,1); count must reflect this, not literal 'Binary'."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    prob,Cplan,V,traj,attacks,T,legE,thru=rp._build(f33,scen,1.0,2,2,"A",0.2,0.0)
    naive_binary_count=sum(1 for v in prob.variables() if v.cat=="Binary")
    correct_binary_count=sum(1 for v in prob.variables() if v.cat=="Integer" and v.lowBound==0 and v.upBound==1)
    assert naive_binary_count==0, "PuLP behavior changed - naive count no longer 0, recheck"
    assert correct_binary_count==len(scen["bess_cand"]), \
        f"expected {len(scen['bess_cand'])} binaries, got {correct_binary_count}"
    print(f"SCALABILITY BINARY COUNT PASS: naive count={naive_binary_count} (wrong), "
          f"corrected count={correct_binary_count} (= {len(scen['bess_cand'])} BESS sites, right)")

if __name__=="__main__": test()
