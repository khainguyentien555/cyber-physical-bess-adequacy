"""
run_cost_surface_vol.py
(F) Cost-ratio sensitivity: does tau_crit persist/shift/vanish under cost multipliers?
    tau_crit(cost) = first latency where contracted curtailment drops below 90% of
    its zero-latency value (portfolio switching onset).
(H) Latency-readiness adequacy surface E_B*(tau, s_ready).
(G) Value of latency reduction VoL_k = [C*(tau_k)-C*(tau_{k-1})]/dtau.
All at dt=5min, Tev=Trec=6, arch A, rho=1, Gamma=2, IEEE33. Writes JSON.
"""
import json, sys, time, os
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp

BASE_COST = dict(rp.COST)
LATS = [0,1,2,3,4,5]                     # 0..25 min

def sweep_lat(f, scen, soc_ready=None):
    rows=[]
    for lat in LATS:
        r=rp.solve_v3(f,scen,1.0,2,latency=lat,arch="A",lex=False,soc_ready=soc_ready)
        if r["feasible"]:
            rows.append(dict(lat_min=lat*5,cost=r["cost"],
                P=round(sum(r["plan"]["Pbar"].values()),3),
                E=round(sum(r["plan"]["Ebar"].values()),3),
                C=round(sum(r["plan"]["Cc"].values()),3),
                sites=sum(r["plan"]["y"].values())))
        else:
            rows.append(dict(lat_min=lat*5,status="INFEASIBLE"))
    return rows

def tau_crit(rows):
    c0=rows[0].get("C")
    if c0 is None or c0<1e-4: return None
    for r in rows:
        if "C" in r and r["C"]<0.9*c0: return r["lat_min"]
    return None   # no switching within range

if __name__=="__main__":
    raise SystemExit("superseded: run src/run_surfaces_resumable.py cost_surface_vol (checkpointed); this module is kept as a library")
    d=sys.argv[1] if len(sys.argv)>1 else "../data"
    f33,_=load_feeders(d); scen=evcs_scenario(f33)
    out={}
    t0=time.time()
    # ---- F: cost multipliers (OAT) ----
    cases={"base":{}, "curt_x0.5":{"curt_kUSD_per_MW_yr":0.5},
           "curt_x2":{"curt_kUSD_per_MW_yr":2.0}, "curt_x4":{"curt_kUSD_per_MW_yr":4.0},
           "bess_x0.5":{"bess_power_kUSD_per_MW_yr":0.5,"bess_energy_kUSD_per_MWh_yr":0.5},
           "bess_x2":{"bess_power_kUSD_per_MW_yr":2.0,"bess_energy_kUSD_per_MWh_yr":2.0}}
    cs={}
    for name,mult in cases.items():
        rp.COST=dict(BASE_COST)
        for k,m in mult.items(): rp.COST[k]=BASE_COST[k]*m
        rows=sweep_lat(f33,scen)
        cs[name]={"tau_crit_min":tau_crit(rows),"sweep":rows}
        print(f"[F] {name}: tau_crit={cs[name]['tau_crit_min']} min | "
              f"E@25min={rows[-1].get('E')} C@0={rows[0].get('C')} C@25={rows[-1].get('C')}")
    rp.COST=dict(BASE_COST)
    out["cost_sensitivity"]=cs
    # ---- H: latency-readiness surface ----
    surf={}
    for sr in (0.2,0.5,0.8):
        rows=sweep_lat(f33,scen,soc_ready=sr)
        surf[f"ready_{sr}"]=rows
        print(f"[H] s_ready={sr}: E(tau)={[r.get('E') for r in rows]}")
    out["surface"]=surf
    # ---- G: VoL from base sweep ----
    base=cs["base"]["sweep"]
    vol=[]
    for i in range(1,len(base)):
        if "cost" in base[i] and "cost" in base[i-1]:
            vol.append({"from_min":base[i-1]["lat_min"],"to_min":base[i]["lat_min"],
                        "kUSD_per_yr_per_min":round((base[i]["cost"]-base[i-1]["cost"])/5.0,3)})
    out["value_of_latency"]=vol
    print("[G] VoL (k$/yr per min):",[v["kUSD_per_yr_per_min"] for v in vol])
    os.makedirs("../results/current",exist_ok=True)
    json.dump(out,open("../results/current/cost_surface_vol.json","w"),indent=2)
    print(f"done in {time.time()-t0:.0f}s -> results/current/cost_surface_vol.json")
