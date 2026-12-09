"""
run_crossfeeder_siting.py
Gate 8 (cross-feeder): run the latency-readiness mechanism on BOTH 33 & 69-bus.
Gate 12 (siting): ablate #allowed BESS sites; report bus-level allocation.
Writes results/current/crossfeeder_siting.json.
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

LATS=[0,1,2,3,4,5]  # 0..25 min at dt=5
READY=[0.2,0.5,0.8]

def surface(f,scen):
    out={}
    for sr in READY:
        row=[]
        for lat in LATS:
            r=rp.solve_v3(f,scen,1.0,2,latency=lat,arch="A",lex=False,soc_ready=sr)
            if r["feasible"]:
                row.append(dict(lat=lat*5,P=round(sum(r["plan"]["Pbar"].values()),3),
                    E=round(sum(r["plan"]["Ebar"].values()),3),
                    C=round(sum(r["plan"]["Cc"].values()),3),
                    sites=sum(r["plan"]["y"].values()),cost=r["cost"]))
            else: row.append(dict(lat=lat*5,status="INFEAS"))
        out[f"ready_{sr}"]=row
    return out

def siting_ablation(f,scen,lat=2,sr=0.2):
    """Limit number of allowed BESS sites by a cardinality cap on y."""
    cand=scen["bess_cand"]; res={}
    # base: all sites allowed
    for cap in (1,2,3,4):
        # brute force: try all site subsets of size <=cap, pick min-cost feasible
        from itertools import combinations
        best=None
        for k in range(1,cap+1):
            for combo in combinations(cand,k):
                fixmask={b:(1 if b in combo else 0) for b in cand}
                # allow only these sites: force y_b=0 for others via fix on Pbar/Ebar=0
                r=_solve_sites(f,scen,lat,sr,combo)
                if r and r["feasible"] and (best is None or r["cost"]<best["cost"]):
                    best={"cost":r["cost"],"sites":list(combo),
                          "Pbar":r["plan"]["Pbar"],"Ebar":r["plan"]["Ebar"],
                          "Cc":round(sum(r["plan"]["Cc"].values()),3)}
        res[f"max_{cap}_sites"]=best
    return res

def _solve_sites(f,scen,lat,sr,allowed):
    """Solve with BESS allowed only at `allowed` buses (others forced 0)."""
    import pulp
    # quick hack: temporarily restrict candidate set
    orig=scen["bess_cand"]; scen=dict(scen); scen["bess_cand"]=list(allowed)
    r=rp.solve_v3(f,scen,1.0,2,latency=lat,arch="A",lex=False,soc_ready=sr)
    scen["bess_cand"]=orig
    return r

if __name__=="__main__":
    raise SystemExit("superseded: run src/run_surfaces_resumable.py crossfeeder_surface (checkpointed); this module is kept as a library")
    d=sys.argv[1] if len(sys.argv)>1 else "../data"
    f33,f69=load_feeders(d); out={}
    for f in (f33,f69):
        scen=evcs_scenario(f)
        print(f"=== {f.name}: latency-readiness surface ===")
        s=surface(f,scen); out[f"{f.name}_surface"]=s
        for sr in READY:
            Es=[r.get("E") for r in s[f"ready_{sr}"]]
            print(f"  s_ready={sr}: E(tau)={Es}")
        print(f"=== {f.name}: siting ablation (lat=10min, s_ready=0.2) ===")
        ab=siting_ablation(f,scen); out[f"{f.name}_siting"]=ab
        for cap,best in ab.items():
            if best: print(f"  {cap}: sites={best['sites']} cost={best['cost']:.2f} "
                            f"totP={sum(best['Pbar'].values()):.3f} totE={sum(best['Ebar'].values()):.3f}")
            else: print(f"  {cap}: INFEASIBLE")
    os.makedirs("../results/current",exist_ok=True)
    json.dump(out,open("../results/current/crossfeeder_siting.json","w"),indent=2)
    print("wrote crossfeeder_siting.json")
