"""
run_branch_sensitivity_69.py
Reduced IEEE69 branch-rating cross-check: alpha={1.2,1.6,2.0} x latency={10,25}min
x readiness={0.2,0.8}. Generates results/current/branch_sensitivity_69.json.
Provenance: registered in registry_v4.json under gate3_branch_rating_sensitivity_69bus_reduced.
"""
import json, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from build_scenario import derive_branch_limits
from scenario import evcs_scenario, CFG
import robust_planner_v3 as rp

def main(datadir="../data"):
    f69 = load_feeders(datadir)[1]
    scen = evcs_scenario(f69)
    tan_phi = scen["clusters"]["C1"]["tan_phi"]
    cluster_buses = [c["bus"] for c in scen["clusters"].values()]
    pev = np.array([c["P_ev0"] for c in scen["clusters"].values()])
    vslack = CFG["electrical"]["Vslack_pu"]
    raw = derive_branch_limits(f69, cluster_buses, pev, tan_phi, vslack, headroom=0.0)
    out = {}
    for alpha in (1.2, 1.6, 2.0):
        sc = dict(scen); sc["branch_limits_MVA"] = {k: v*alpha for k, v in raw.items()}
        row = {}
        for sr in (0.2, 0.8):
            vals = []
            for lat in (2, 5):   # 10 min, 25 min
                r = rp.solve_v3(f69, sc, 1.0, 2, latency=lat, arch="A", lex=False, soc_ready=sr)
                vals.append(round(sum(r["plan"]["Ebar"].values()), 3) if r["feasible"] else None)
            row[f"ready_{sr}"] = vals
        ratios = [round(row["ready_0.8"][i]/row["ready_0.2"][i], 2)
                  if row["ready_0.2"][i] and row["ready_0.2"][i] > 1e-6 else 1.0 for i in range(2)]
        out[f"alpha_{alpha}"] = {"E_ready0.2_at_lat_10_25": row["ready_0.2"],
                                 "E_ready0.8_at_lat_10_25": row["ready_0.8"],
                                 "readiness_ratio": ratios}
        print(f"69-bus alpha={alpha}: E(0.2)={row['ready_0.2']} E(0.8)={row['ready_0.8']} ratio={ratios}")
    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/branch_sensitivity_69.json", "w"), indent=2)
    print("wrote ../results/current/branch_sensitivity_69.json")
    return out

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../data")
