"""Gate 3 corrected: readiness amplification ranges ~1.0x (short latency, high
headroom) to ~6x+ (long latency, tight network) - NOT uniformly 3.2-6.6x."""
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
    # loose network + short latency -> ratio near 1 (weak/no readiness effect)
    sc_loose=dict(scen); sc_loose["branch_limits_MVA"]={k:v*2.0 for k,v in raw.items()}
    e02=sum(rp.solve_v3(f33,sc_loose,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2)["plan"]["Ebar"].values())
    e08=sum(rp.solve_v3(f33,sc_loose,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.8)["plan"]["Ebar"].values())
    ratio_loose_short = (e08/e02) if e02>1e-6 else 1.0
    assert ratio_loose_short < 1.5, f"expected near-1x ratio at loose+short, got {ratio_loose_short}"
    # tight network + long latency -> large ratio
    sc_tight=dict(scen); sc_tight["branch_limits_MVA"]={k:v*1.2 for k,v in raw.items()}
    e02b=sum(rp.solve_v3(f33,sc_tight,1.0,2,latency=5,arch="A",lex=False,soc_ready=0.2)["plan"]["Ebar"].values())
    e08b=sum(rp.solve_v3(f33,sc_tight,1.0,2,latency=5,arch="A",lex=False,soc_ready=0.8)["plan"]["Ebar"].values())
    ratio_tight_long = (e08b/e02b) if e02b>1e-6 else 1.0
    assert ratio_tight_long > 3.0, f"expected strong amplification at tight+long, got {ratio_tight_long}"
    print(f"GATE3 RATIO RANGE PASS: loose+short ratio={ratio_loose_short:.2f} (~1x), "
          f"tight+long ratio={ratio_tight_long:.2f} (>3x) - amplification is CONDITIONAL, not uniform")

if __name__=="__main__": test()
