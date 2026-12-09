"""Gate 4: per-site PMAX/EMAX caps must NOT drive the result. Verify plan is
invariant when caps are relaxed to effectively nonbinding values."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    BP,BE=rp.PMAX,rp.EMAX
    try:
        for sr in (0.2,0.8):
            base=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=sr)
            rp.PMAX,rp.EMAX=100.0,500.0
            relaxed=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=sr)
            rp.PMAX,rp.EMAX=BP,BE
            assert abs(base["cost"]-relaxed["cost"])<1e-2, \
                f"caps bind at s_ready={sr}: {base['cost']} vs {relaxed['cost']}"
            mp=max(base["plan"]["Pbar"].values()); me=max(base["plan"]["Ebar"].values())
            assert mp<BP-1e-3 and me<BE-1e-3, f"per-site cap binding: P={mp}/{BP} E={me}/{BE}"
    finally:
        rp.PMAX,rp.EMAX=BP,BE
    print("PMAX/EMAX NONBINDING PASS: result invariant under 100MW/500MWh caps; per-site caps never bind")

if __name__=="__main__": test()
