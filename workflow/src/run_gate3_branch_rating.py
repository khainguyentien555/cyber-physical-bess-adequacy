"""
run_gate3_branch_rating.py
R1: Smax_l = alpha * Sbase_peak_l, alpha in {1.2,1.4,1.6,1.8,2.0} (current=1.6)
R2: Smax_l = max(alpha*Sbase_peak_l, S_floor), floor in {0.3,0.5} MVA
R3: discrete classes {0.5,1,2,4,8} MVA, round up to nearest class >= alpha*base
For each: rerun latency sweep (0,10,25 min) x readiness (0.2,0.8), check
P/E/cost + AC feasibility (via ac_certify_v3.certify), on IEEE 33-bus.
Determine whether mechanism (power const, energy latency/readiness-driven,
readiness dominant) survives.
"""
import json, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from build_scenario import derive_branch_limits
from scenario import evcs_scenario, CFG
import robust_planner_v3 as rp
from ac_certify_v3 import certify

LATS = [0, 2, 5]   # 0, 10, 25 min
READY = [0.2, 0.8]
CLASSES = [0.5, 1.0, 2.0, 4.0, 8.0]

def get_raw(f, scen):
    tan_phi = scen["clusters"]["C1"]["tan_phi"]
    cluster_buses = [c["bus"] for c in scen["clusters"].values()]
    pev = np.array([c["P_ev0"] for c in scen["clusters"].values()])
    vslack = CFG["electrical"]["Vslack_pu"]
    return derive_branch_limits(f, cluster_buses, pev, tan_phi, vslack, headroom=0.0)

def variant_scen(scen, raw, kind, param):
    sc = dict(scen)
    if kind == "R1":
        lim = {k: v*param for k, v in raw.items()}
    elif kind == "R2":
        alpha, floor = param
        lim = {k: max(v*alpha, floor) for k, v in raw.items()}
    elif kind == "R3":
        alpha = param
        lim = {}
        for k, v in raw.items():
            target = v*alpha
            lim[k] = min([c for c in CLASSES if c >= target], default=CLASSES[-1])
    sc["branch_limits_MVA"] = lim
    return sc

def run_case(f, sc):
    row = {}
    for sr in READY:
        vals = []
        for lat in LATS:
            r = rp.solve_v3(f, sc, 1.0, 2, latency=lat, arch="A", lex=False, soc_ready=sr)
            if r["feasible"]:
                r2 = rp.solve_v3(f, sc, 1.0, 2, latency=lat, arch="A", lex=False,
                                 soc_ready=sr, return_traj=True)
                c = certify(f, sc, r2)
                vals.append(dict(lat=lat*5, P=round(sum(r["plan"]["Pbar"].values()),3),
                    E=round(sum(r["plan"]["Ebar"].values()),3), cost=r["cost"],
                    ac_viol=c["hard_violations"], ac_vmin=c["worst_Vmin"]))
            else:
                vals.append(dict(lat=lat*5, status="INFEAS"))
        row[f"ready_{sr}"] = vals
    return row

if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, _ = load_feeders(d)
    scen = evcs_scenario(f33)
    raw = get_raw(f33, scen)
    out = {}
    print("=== R1: proportional headroom alpha sweep ===")
    for alpha in (1.2, 1.4, 1.6, 1.8, 2.0):
        sc = variant_scen(scen, raw, "R1", alpha)
        row = run_case(f33, sc)
        out[f"R1_alpha_{alpha}"] = row
        p02 = [v.get("P") for v in row["ready_0.2"]]; e02 = [v.get("E") for v in row["ready_0.2"]]
        e08 = [v.get("E") for v in row["ready_0.8"]]
        viol = sum(v.get("ac_viol", 0) for v in row["ready_0.2"]+row["ready_0.8"] if "ac_viol" in v)
        print(f"  alpha={alpha}: P(0.2)={p02}  E(0.2)={e02}  E(0.8)={e08}  AC_hard_viol_total={viol}")
    print("=== R2: floor variants (alpha=1.6 base) ===")
    for floor in (0.3, 0.5):
        sc = variant_scen(scen, raw, "R2", (1.6, floor))
        row = run_case(f33, sc)
        out[f"R2_floor_{floor}"] = row
        e02 = [v.get("E") for v in row["ready_0.2"]]
        print(f"  floor={floor}: E(0.2)={e02}")
    print("=== R3: discrete rating classes {0.5,1,2,4,8} MVA ===")
    for alpha in (1.6,):
        sc = variant_scen(scen, raw, "R3", alpha)
        row = run_case(f33, sc)
        out["R3_discrete"] = row
        e02 = [v.get("E") for v in row["ready_0.2"]]
        e08 = [v.get("E") for v in row["ready_0.8"]]
        print(f"  discrete: E(0.2)={e02}  E(0.8)={e08}")
    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/branch_sensitivity.json", "w"), indent=2)
    print("\nwrote ../results/current/branch_sensitivity.json")
