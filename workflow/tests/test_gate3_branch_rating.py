"""Gate 3: mechanism survives branch-rating reformulation (R1/R2/R3), but
magnitude is rating-dependent - test the QUALITATIVE pattern, not exact numbers."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from build_scenario import derive_branch_limits
from scenario import evcs_scenario, CFG
import robust_planner_v3 as rp
import numpy as np

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    tan_phi=scen["clusters"]["C1"]["tan_phi"]
    cluster_buses=[c["bus"] for c in scen["clusters"].values()]
    pev=np.array([c["P_ev0"] for c in scen["clusters"].values()])
    vslack=CFG["electrical"]["Vslack_pu"]
    raw=derive_branch_limits(f33,cluster_buses,pev,tan_phi,vslack,headroom=0.0)
    for alpha in (1.2, 2.0):
        sc=dict(scen); sc["branch_limits_MVA"]={k:v*alpha for k,v in raw.items()}
        e02=sum(rp.solve_v3(f33,sc,1.0,2,latency=5,arch="A",lex=False,soc_ready=0.2)["plan"]["Ebar"].values())
        e08=sum(rp.solve_v3(f33,sc,1.0,2,latency=5,arch="A",lex=False,soc_ready=0.8)["plan"]["Ebar"].values())
        assert e08>e02*2.5, f"readiness must still dominate at alpha={alpha}: E(0.2)={e02} E(0.8)={e08}"
        e_lat0=sum(rp.solve_v3(f33,sc,1.0,2,latency=0,arch="A",lex=False,soc_ready=0.2)["plan"]["Ebar"].values())
        assert e_lat0==0 and e02>0, f"energy must still be latency-driven at alpha={alpha}"
    print("GATE 3 PASS: mechanism (latency-driven + readiness-dominant energy) survives "
          "alpha in [1.2,2.0]; ABSOLUTE MW/MWh values are rating-dependent (not universal constants)")

if __name__=="__main__": test()
