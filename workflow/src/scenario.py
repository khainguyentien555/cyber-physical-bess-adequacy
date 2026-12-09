"""
scenario.py  (GENERATED-CONSUMER)
Loads scenario parameters from ../results/generated_scenario.json, which is
produced by build_scenario.py from config/config.yml. No hardcoded capacities.
"""
import json, os, yaml
import numpy as np

_HERE = os.path.dirname(__file__)
_GEN = os.path.join(_HERE, "..", "results", "generated_scenario.json")
_CFG = os.path.join(_HERE, "..", "config", "config.yml")


def _load_cfg():
    return yaml.safe_load(open(_CFG))


def _load_gen():
    if not os.path.exists(_GEN):
        raise FileNotFoundError("Run build_scenario.py first to generate scenario.")
    return json.load(open(_GEN))


CFG = _load_cfg()
LIMITS = {
    "Vslack": CFG["electrical"]["Vslack_pu"],
    "Vmin": CFG["electrical"]["Vmin_emergency_pu"],       # hard event limit
    "Vmin_normal": CFG["electrical"]["Vmin_normal_pu"],
    "Vmax": CFG["electrical"]["Vmax_pu"],
    "Ssub_MVA": CFG["thermal"]["Ssub_MVA"],
}
EVENT = CFG["event"]
COST = CFG["cost"]


def evcs_scenario(feeder, buildout="high"):
    gen = _load_gen()
    g = gen[feeder.name]
    clusters = {}
    for c, cl in g["clusters"].items():
        clusters[c] = {"bus": cl["bus"], "mid": cl["mid"],
                       "P_ev0": cl["P_ev0"], "P_cap": cl["P_cap"],
                       "tan_phi": cl["tan_phi"]}
    return {
        "clusters": clusters,
        "bess_cand": g["bess_cand"],
        "bess_cand_mids": g["bess_cand_mids"],
        "branch_limits_MVA": {int(k): v for k, v in g["branch_limits_MVA"].items()},
        "Ssub_MVA": g["Ssub_MVA"],
        "pf_evcs": CFG["buildout"]["pf_evcs"],
        "buildout": buildout,
    }
