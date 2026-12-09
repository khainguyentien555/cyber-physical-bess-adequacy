"""Independent nonlinear-AC single-site audit: no bus on either feeder admits
any AC-feasible single-BESS injection -> distributed necessity is AC-supported."""
import sys, os, json
def test():
    here=os.path.dirname(__file__)
    p=os.path.join(here,"..","results","current","ac_single_site_audit_v2.json")
    assert os.path.exists(p), "run run_ac_single_site_audit_v2.py first"
    d=json.load(open(p))
    for fk in ("IEEE33","IEEE69"):
        assert d[fk]["any_single_bus_viable"] is False, \
            f"{fk}: a single bus IS viable under scenario-dependent recourse - weaken the claim"
        assert d[fk]["n_buses_tested"]>=32
        assert d[fk]["injection_range_MW"][1]>=50.0, "injection sweep must reach >=50 MW"
        # margin must be well clear of the boundary (not a resolution artifact)
        assert d[fk]["least_violating_bus_margin"]>0.5, \
            f"{fk}: least-violating margin {d[fk]['least_violating_bus_margin']} is near-boundary"
        assert "scenario-dependent" in d[fk]["semantics"]
    assert "no single site viable" in d["_verdict"]   # conditional wording; no universal necessity claim
    print(f"AC SINGLE-SITE AUDIT v2 PASS: {d['IEEE33']['n_buses_tested']}+{d['IEEE69']['n_buses_tested']} "
          f"buses, scenario-dependent recourse, adaptive refinement; no viable single site "
          f"(least margins {d['IEEE33']['least_violating_bus_margin']}/{d['IEEE69']['least_violating_bus_margin']})")
if __name__=="__main__": test()
