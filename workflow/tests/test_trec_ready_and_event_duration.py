"""Gate 4: (a) Trec x s_ready - at Trec>=60min, s_ready=0.9 is feasible with the
SAME 0.420 MWh installed energy (time substitutes for capacity); at Trec<=30min
s_ready=0.9 is infeasible. (b) event-duration is NON-monotonic: Tev=15min needs
MORE energy (0.631) than 30/60min (0.420) because the post-latency correction
window shrinks to 1 step and contracted correction is dropped entirely."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    B=dict(EVENT)
    try:
        # (a) time substitutes for capacity
        EVENT["n_recovery"]=6   # 30 min
        r30=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.9)
        assert not r30["feasible"], "s_ready=0.9 @30min recovery must be infeasible"
        EVENT["n_recovery"]=12  # 60 min
        r60=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.9)
        assert r60["feasible"]
        E60=sum(r60["plan"]["Ebar"].values())
        assert abs(E60-0.420)<0.01, f"expected same 0.420 MWh at 60min/0.9, got {E60}"
        # (b) event-duration non-monotonicity
        EVENT.update(B)
        EVENT["n_periods"]=3    # 15 min event
        r15=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2)
        E15=sum(r15["plan"]["Ebar"].values()); C15=sum(r15["plan"]["Cc"].values())
        EVENT["n_periods"]=6    # 30 min event
        r30e=rp.solve_v3(f33,scen,1.0,2,latency=2,arch="A",lex=False,soc_ready=0.2)
        E30=sum(r30e["plan"]["Ebar"].values()); C30=sum(r30e["plan"]["Cc"].values())
        assert E15>E30, f"Tev=15min must need MORE energy than 30min: {E15} vs {E30}"
        assert C15<1e-3 and C30>1.0, f"Tev=15 must drop correction contract entirely: C15={C15} C30={C30}"
    finally:
        for k in B: EVENT[k]=B[k]
    print(f"TREC/EVENT PASS: s_ready=0.9 infeasible@30min -> feasible@60min with same E=0.420 MWh; "
          f"Tev=15min non-monotonic (E={E15:.3f}>{E30:.3f}) via full correction-contract dropout (C={C15:.3f})")

if __name__=="__main__": test()
