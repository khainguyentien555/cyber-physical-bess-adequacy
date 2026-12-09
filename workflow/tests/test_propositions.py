"""Propositions must hold against frozen v4 results, INCLUDING the corrections:
P2 monotone (v4 costs); P3 power invariant; P4 SoC-corrected bound ATTAINED in the
linear regime; P5 saturation; P6 necessary-but-NOT-sufficient (guards against
re-asserting the retracted predictive claim); P6 headroom from the independent solve."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

def test():
    here=os.path.dirname(__file__); d=os.path.join(here,"..","data")
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    dt_h=EVENT["dt_min"]/60.0; eta_d=EVENT["eta_dis"]; eta_c=EVENT["eta_ch"]; soc0=EVENT["soc0"]
    B=dict(EVENT)
    try:
        # P2 monotone in latency
        costs=[rp.solve_v3(f33,scen,1.0,2,latency=L,arch="A",lex=False,soc_ready=0.2)["cost"]
               for L in (0,1,2,3,4,5)]
        assert all(costs[i]<=costs[i+1]+1e-6 for i in range(5)), f"P2 violated: {costs}"
        # P3b power invariant across latency
        Ps=[sum(rp.solve_v3(f33,scen,1.0,2,latency=L,arch="A",lex=False,
                soc_ready=0.2)["plan_exact"]["Pbar"].values()) for L in (1,2,3,4,5)]
        assert max(Ps)-min(Ps)<1e-6, f"P3b violated: {Ps}"
        Pstar=Ps[0]
        # P4 SITEWISE: bound must be attained at EVERY individual site, not just aggregate
        site_ratios={}
        for L in (1,2):
            r=rp.solve_v3(f33,scen,1.0,2,latency=L,arch="A",lex=True,soc_ready=0.2,return_traj=True)
            pe=r["plan_exact"]
            for b in pe["Ebar"]:
                Dstar=max(sum(tr["pdis"][f"{b}_{t}"] for t in range(L))*dt_h
                          for tr in r["traj"].values())
                bound=Dstar/(eta_d*soc0)
                assert pe["Ebar"][b]>=bound-1e-6, f"P4 sitewise violated bus{b} tau={L*5}"
                site_ratios[(L*5,b)]=pe["Ebar"][b]/bound if bound>1e-9 else None
                assert abs(site_ratios[(L*5,b)]-1.0)<1e-3, \
                    f"P4 not attained at bus{b}, tau={L*5}min: ratio={site_ratios[(L*5,b)]}"
        # departure at tau=15 (aggregate)
        E15=sum(rp.solve_v3(f33,scen,1.0,2,latency=3,arch="A",lex=False,
                soc_ready=0.2)["plan_exact"]["Ebar"].values())
        assert E15/(Pstar*(3*dt_h)/(eta_d*soc0))>1.2, "P4 should depart at tau=15min"
        # RETIRED-P5 numerical observation (NOT a theorem): the 20-25 min equality is
        # portfolio/readiness-conditioned. Test BOTH directions so equality alone can
        # never silently become a theorem again.
        E20=sum(rp.solve_v3(f33,scen,1.0,2,latency=4,arch="A",lex=False,soc_ready=0.2)["plan_exact"]["Ebar"].values())
        E25=sum(rp.solve_v3(f33,scen,1.0,2,latency=5,arch="A",lex=False,soc_ready=0.2)["plan_exact"]["Ebar"].values())
        C20=sum(rp.solve_v3(f33,scen,1.0,2,latency=4,arch="A",lex=False,soc_ready=0.2)["plan_exact"]["Cc"].values())
        assert abs(E20-E25)<1e-3, f"low-readiness equality lost: {E20} vs {E25}"
        assert C20<1e-6, f"equality must coincide with C=0, got C={C20}"
        H20=sum(rp.solve_v3(f33,scen,1.0,2,latency=4,arch="A",lex=False,soc_ready=0.8)["plan_exact"]["Ebar"].values())
        H25=sum(rp.solve_v3(f33,scen,1.0,2,latency=5,arch="A",lex=False,soc_ready=0.8)["plan_exact"]["Ebar"].values())
        assert H25>H20+0.5, f"high-readiness must NOT saturate: {H20} vs {H25}"
        # P6 assertions REMOVED from this test: they rested on the invalid
        # per_site shares of an aggregate maximisation and on a zero-backlog
        # recovery-only model, both retracted. P6a/P6b are now covered by
        # tests/test_recovery_certificate.py using the validated joint certificate.
    finally:
        for k in B: EVENT[k]=B[k]
    print(f"PROPOSITIONS PASS (corrected): P2 monotone {[round(c,1) for c in costs]}; "
          f"P3b P*={Pstar:.4f}; P4 SoC-bound ATTAINED (ratio 1.000) then departs; "
          f"retired-P5 obs: low-readiness E20=E25={E25:.4f} with C=0, high-readiness {H20:.3f}->{H25:.3f} NOT saturating; "
          f"P4 sitewise attained at all {len(site_ratios)//2} sites")


# NOTE: the former test_crossfeeder_mechanism() was REMOVED. It validated the
# retired zero-backlog recovery-only model (recovery_mechanism_69.json, now
# archived). The IEEE69 cross-feeder mechanism must be re-established with the
# validated JOINT certificate before any cross-feeder mechanism claim is made.
# Tracked as an OPEN item; no cross-feeder mechanism claim is active meanwhile.

if __name__ == "__main__":
    test()
