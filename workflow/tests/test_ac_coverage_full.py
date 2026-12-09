"""Full AC battery coverage: every primary plan certified with ZERO hard
violations, and coverage includes all required case families."""
import sys, os, json
def test():
    here=os.path.dirname(__file__)
    p=os.path.join(here,"..","results","current","ac_certification_full.json")
    assert os.path.exists(p), "ac_certification_full.json missing - run run_full_ac_battery.py"
    d=json.load(open(p))
    s=d["_summary"]
    assert s["total_hard_violations"]==0, f"AC hard violations present: {s['total_hard_violations']}"
    assert s["total_operating_points_checked"]>4000, f"coverage too low: {s['total_operating_points_checked']}"
    assert s["ac_planning_margin"]==0.99
    # required case families present
    r33=d["IEEE33"]; r69=d["IEEE69"]
    for lat in (0,5,10,15,20,25):
        assert f"latency_{lat}min" in r33 and f"latency_{lat}min" in r69, f"missing latency_{lat}min"
    for sr in (0.2,0.5,0.8):
        assert f"readiness_{sr}" in r33
    for fam in ("recovery_60min_ready0.8","event_15min_nonmonotonic","branch_alpha_1.2",
                "branch_alpha_2.0","cost_cheap_curt","cost_expensive_bess",
                "oos_replay_Gamma3","oos_replay_Gamma4","archB_latency_10min"):
        assert fam in r33, f"missing required AC case: {fam}"
    # every feasible entry must have zero violations
    for fk in ("IEEE33","IEEE69"):
        for k,v in d[fk].items():
            if v.get("feasible"):
                assert v["hard_violations"]==0, f"{fk}/{k} has violations"
    print(f"AC COVERAGE FULL PASS: {s['total_operating_points_checked']} operating points, "
          f"{s['total_hard_violations']} hard violations, all required case families present")
if __name__=="__main__": test()
