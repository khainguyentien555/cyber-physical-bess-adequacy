"""
ac_certify_v3.py — genuine full-trajectory AC certification.
Includes BESS charging in reconstruction; treats branch and substation
apparent-power overloads as HARD infeasibility; logs every violation.
"""
import json, sys, os
import numpy as np
from itertools import combinations
from network_loader import load_feeders
from scenario import evcs_scenario, LIMITS
from robust_planner_v3 import solve_v3
from ac_powerflow import ac_pf

TOL_V = 1e-3
TOL_S = 1e-3   # relative


def certify(feeder, scen, res):
    clusters=list(scen["clusters"].keys()); cand=scen["bess_cand"]
    blim=scen["branch_limits_MVA"]; Ssub=scen["Ssub_MVA"]; T=res["T"]
    viol=[]; worstV=2.0; maxSover=0.0; checked=0; nonconv=0
    for atk_str,tr in res["traj"].items():
        for t in range(T):
            Pinj=-feeder.Pd.copy(); Qinj=-feeder.Qd.copy()
            for j,cl in scen["clusters"].items():
                s=tr["srv"].get(f"{j}_{t}",cl["P_ev0"])
                Pinj[cl["bus"]]-=s; Qinj[cl["bus"]]-=s*cl["tan_phi"]
            for b in cand:
                pdis=tr["pdis"].get(f"{b}_{t}",0.0); pch=tr["pch"].get(f"{b}_{t}",0.0)
                Pinj[b]+=pdis-pch                      # D2 FIX: include charging
            r=ac_pf(feeder,Pinj,Qinj,vslack=LIMITS["Vslack"]); checked+=1
            if not r["finite"] or not r["converged"]:
                nonconv+=1; viol.append((atk_str,t,"nonconverge",0)); continue
            worstV=min(worstV,r["Vmin"])
            if r["Vmin"]<LIMITS["Vmin"]-TOL_V:
                viol.append((atk_str,t,"Vmin",r["Vmin"]))
            if r["Vmax"]>LIMITS["Vmax"]+TOL_V:
                viol.append((atk_str,t,"Vmax",r["Vmax"]))
            Sbr=np.sqrt(r["br_P"]**2+r["br_Q"]**2)
            for k in range(feeder.nbr):
                if feeder.base_closed[k] and np.isfinite(Sbr[k]):
                    lim=blim.get(k,10.0); over=(Sbr[k]-lim)/lim
                    maxSover=max(maxSover,over)
                    if over>TOL_S: viol.append((atk_str,t,f"branchS_{k}",over))
            head=[k for k in range(feeder.nbr) if feeder.base_closed[k] and feeder.br_from[k]==feeder.slack]
            Psub=sum(r["br_P"][k] for k in head if np.isfinite(r["br_P"][k]))
            Qsub=sum(r["br_Q"][k] for k in head if np.isfinite(r["br_Q"][k]))
            if (np.hypot(Psub,Qsub)-Ssub)/Ssub>TOL_S:
                viol.append((atk_str,t,"substationS",(np.hypot(Psub,Qsub)-Ssub)/Ssub))
    return {"checked":checked,"nonconverged":nonconv,"hard_violations":len(viol),
            "worst_Vmin":round(worstV,4),"max_branchS_over_frac":round(maxSover,5),
            "violation_sample":viol[:5]}


if __name__=="__main__":
    d=sys.argv[1] if len(sys.argv)>1 else "../data"
    f33,f69=load_feeders(d); out={}
    for f in (f33,f69):
        scen=evcs_scenario(f)
        for lat,arch in [(0,"A"),(2,"A"),(3,"A"),(2,"B")]:
            res=solve_v3(f,scen,1.0,2,latency=lat,arch=arch,return_traj=True)
            if not res["feasible"]: out[f"{f.name}_lat{lat*5}_{arch}"]={"status":res["status"]}; continue
            c=certify(f,scen,res)
            out[f"{f.name}_lat{lat*5}min_{arch}"]={"cost":res["cost"],**c}
            print(f"{f.name} lat{lat*5}min arch{arch}: hard_viol={c['hard_violations']} "
                  f"Vmin={c['worst_Vmin']} maxSover={c['max_branchS_over_frac']} checked={c['checked']}")
    os.makedirs("../results/current",exist_ok=True)
    json.dump(out,open("../results/current/ac_certification_v3.json","w"),indent=2)
    print("wrote ../results/current/ac_certification_v3.json")
