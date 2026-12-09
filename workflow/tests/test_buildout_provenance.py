"""4.2 regression: build_scenario derivation reproduces every scenario capacity
and intended Vmin is exactly the config target."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from network_loader import load_feeders
from build_scenario import build
import yaml

def test_provenance():
    here = os.path.dirname(__file__)
    d = os.path.join(here, "..", "data")
    c = os.path.join(here, "..", "config", "config.yml")
    cfg = yaml.safe_load(open(c))
    out = build(d, c)
    div = cfg["buildout"]["diversity"]
    for key in ("IEEE33", "IEEE69"):
        assert abs(out[key]["intended_vmin"] - cfg["electrical"]["intended_target_Vmin"]) < 1e-3, \
            f"{key} intended Vmin off target"
        for c_, cl in out[key]["clusters"].items():
            assert abs(cl["P_cap"] - cl["P_ev0"]/div) < 1e-3, f"{key}{c_} cap!=P_ev0/div"
    print("BUILDOUT PROVENANCE PASS: caps = P_ev0/diversity, intended Vmin = target")

if __name__ == "__main__":
    test_provenance()
