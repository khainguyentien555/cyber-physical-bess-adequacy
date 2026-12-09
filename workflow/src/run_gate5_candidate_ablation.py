"""
run_gate5_candidate_ablation.py
Gate 5: is distributed BESS PHYSICALLY necessary, or only economically preferred
under the co-located candidate set? Test expanded candidate sets and remove
PMAX/EMAX artifacts (very large single-site power/energy) before concluding.

Candidate sets tested (both feeders):
  S1 distributed  : current cluster-co-located candidates (baseline)
  S2 centralized  : ONE bus adjacent to substation, PMAX/EMAX swept incl. very large
  S3 upstream     : major junction (branch-point) buses only
  S4 combined     : S1 + S3
Site-count ablation (max_sites in {1,2,3,unrestricted}) x PMAX multiplier
{1x,2x,4x,'huge'} applied on top of each candidate set.
"""
import json, sys, os, copy
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

BASE_PMAX, BASE_EMAX = rp.PMAX, rp.EMAX   # 2.0 MW / 4.0 MWh per site (config)
HUGE_P, HUGE_E = 50.0, 200.0              # effectively unbounded for this feeder scale

def junctions(f):
    children={i:0 for i in range(f.n)}
    for k in range(f.nbr):
        if f.base_closed[k]: children[f.br_from[k]]+=1
    return [i for i,c in children.items() if c>=2]

def try_solve(f, scen, cand, max_sites, pmult, emult, lat=2, sr=0.2):
    rp.PMAX = BASE_PMAX*pmult if pmult!='huge' else HUGE_P
    rp.EMAX = BASE_EMAX*emult if emult!='huge' else HUGE_E
    sc = dict(scen); sc["bess_cand"]=list(cand)
    try:
        r = rp.solve_v3(f, sc, 1.0, 2, latency=lat, arch="A", lex=False,
                        soc_ready=sr, max_sites=max_sites)
    finally:
        rp.PMAX, rp.EMAX = BASE_PMAX, BASE_EMAX
    if not r["feasible"]:
        return {"feasible": False, "status": r["status"]}
    return {"feasible": True, "cost": r["cost"],
            "sites": [b for b,v in r["plan"]["y"].items() if v],
            "totP": round(sum(r["plan"]["Pbar"].values()),3),
            "totE": round(sum(r["plan"]["Ebar"].values()),3),
            "Pbar_by_bus": r["plan"]["Pbar"], "Ebar_by_bus": r["plan"]["Ebar"]}

def run_feeder(f):
    scen = evcs_scenario(f)
    cluster_buses = [c["bus"] for c in scen["clusters"].values()]
    junc = junctions(f)
    head = junc[0] if junc else 1   # first junction ~ closest major branch point to substation
    out = {}
    sets = {
        "S1_distributed": cluster_buses,
        "S2_centralized_1bus": [head],
        "S3_upstream_junctions": junc,
        "S4_distributed_plus_upstream": cluster_buses + junc,
    }
    print(f"\n=== {f.name}: junctions={junc}, head_bus={head}, cluster_buses={cluster_buses} ===")
    for name, cand in sets.items():
        out[name] = {}
        pmults = [1,2,4,'huge'] if name=="S2_centralized_1bus" else [1]
        for pm in pmults:
            for ms in (1,2,3,None):
                if ms is not None and ms > len(cand): continue
                r = try_solve(f, scen, cand, ms, pm, pm)
                key = f"maxsites_{ms or 'unrestricted'}_pmax_x{pm}"
                out[name][key] = r
                tag = "FEAS" if r["feasible"] else "INFEAS"
                extra = f"sites={r.get('sites')} P={r.get('totP')} E={r.get('totE')} cost={r.get('cost')}" if r["feasible"] else ""
                print(f"  {name:32s} {key:28s} -> {tag} {extra}")
    return out

if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    results = {}
    for f in (f33, f69):
        results[f.name] = run_feeder(f)
    os.makedirs("../results/current", exist_ok=True)
    json.dump(results, open("../results/current/candidate_ablation.json","w"), indent=2)
    print("\nwrote ../results/current/candidate_ablation.json")
