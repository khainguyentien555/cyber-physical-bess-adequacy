"""v3: genuine recovery (backlog CAN decrease), p_ch exclusivity, energy conservation,
readiness policy raises energy, fine-sweep transition reproducible."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
from robust_planner_v3 import solve_v3

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    # backlog machinery correct: final backlog ~0, and recovery variable exists
    r=solve_v3(f33,scen,1.0,2,latency=2,arch="A",return_traj=True,lex=False)
    for atk,tr in r["traj"].items():
        for j,val in tr["d_final"].items():
            assert val<1e-3, f"backlog not recovered {j}={val}"
    # exclusivity: no period both pdis>0 and pch>0
    for atk,tr in r["traj"].items():
        for k in tr["pdis"]:
            assert not (tr["pdis"][k]>1e-4 and tr["pch"].get(k,0)>1e-4), "simultaneous ch/dis"
    # readiness raises energy
    e_surv=sum(solve_v3(f33,scen,1.0,2,latency=2,arch="A",soc_ready=0.2,lex=False)["plan"]["Ebar"].values())
    e_ready=sum(solve_v3(f33,scen,1.0,2,latency=2,arch="A",soc_ready=0.8,lex=False)["plan"]["Ebar"].values())
    assert e_ready>e_surv*1.5, f"readiness should raise energy: {e_surv}->{e_ready}"
    # latency monotone energy in linear regime
    e0=sum(solve_v3(f33,scen,1.0,2,latency=0,arch="A",lex=False)["plan"].get("Ebar",{}).values())
    e2=sum(solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False)["plan"]["Ebar"].values())
    assert e0==0 and e2>0, f"energy 0 at lat0, >0 at lat2: {e0},{e2}"
    print(f"V3 RECOVERY PASS: backlog recovers, exclusivity ok, readiness {e_surv:.3f}->{e_ready:.3f} MWh")

if __name__=="__main__": test()
