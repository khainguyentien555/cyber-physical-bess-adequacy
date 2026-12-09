"""
robust_planner_v3.py — genuine service-recovery + full-trajectory-consistent planner.

Corrects the two blocking defects:
  D1 (recovery no-op): legitimate demand and malicious excess are separated.
     During the event the utility may curtail legitimate demand (accruing a
     backlog d). During recovery an explicit catch-up charging variable p_rec>0
     lets served legitimate power EXCEED nominal demand (up to P_cap), so the
     backlog actually DECREASES to zero. Recovery charging and BESS recharge both
     load the feeder (network injections), so recovery can be the binding regime.
  D2 (AC omits p_ch): trajectories export p_ch; the AC certifier subtracts it.

Also: latency architecture A (attack-local lockout) vs B (system-wide); readiness
policy (survival vs next-event-ready terminal SoC); true two-pass lexicographic
objective; config-driven PMAX/EMAX; AC safety margin on planning branch limits so
nonlinear AC has zero hard violations.

Windows: event [0,Tev): disturbed, discharge-only BESS. recovery [Tev,Tev+Trec):
nominal demand + catch-up + BESS recharge, charge-only BESS.
"""
import pulp, numpy as np
from itertools import combinations
from scenario import LIMITS, EVENT, COST, CFG

C8 = np.cos(np.pi/8); S2 = np.sqrt(2.0)
PLAN = CFG.get("planning", {})
PMAX = PLAN.get("PMAX_MW", 2.0)
EMAX = PLAN.get("EMAX_MWh", 4.0)
if "ac_branch_margin" not in PLAN:
    raise ValueError("config.yml planning.ac_branch_margin is REQUIRED - no hidden default allowed (Gate 1)")
AC_MARGIN = PLAN["ac_branch_margin"]


def _topology(feeder):
    parent=[-1]*feeder.n; parent_br=[-1]*feeder.n; children={i:[] for i in range(feeder.n)}
    adj={i:[] for i in range(feeder.n)}
    for k in range(feeder.nbr):
        if feeder.base_closed[k]:
            a,b=feeder.br_from[k],feeder.br_to[k]; adj[a].append((b,k)); adj[b].append((a,k))
    vis=[False]*feeder.n; st=[feeder.slack]; vis[feeder.slack]=True; order=[]
    while st:
        u=st.pop(); order.append(u)
        for (v,k) in adj[u]:
            if not vis[v]: vis[v]=True; parent[v]=u; parent_br[v]=k; children[u].append((v,k)); st.append(v)
    return parent,parent_br,children,order


def _octagon(prob,P,Q,S):
    r=C8*S
    prob+=P<=r; prob+=-P<=r; prob+=Q<=r; prob+=-Q<=r
    prob+=(P+Q)<=S2*r; prob+=(P-Q)<=S2*r; prob+=(-P+Q)<=S2*r; prob+=(-P-Q)<=S2*r


def _build(feeder,scen,rho,Gamma,latency,arch,soc_ready,avail_derate,
           dt_override=None,Tev_override=None,Trec_override=None,fix_plan=None,max_sites=None,
           only_attacks=None,readiness_lambda=False,no_backlog=False,
           voltage_relax=0.0,branch_event_multiplier=1.0,branch_recovery_multiplier=1.0,
           pch_recovery_multiplier=1.0):
    clusters=list(scen["clusters"].keys()); cand=scen["bess_cand"]
    parent,parent_br,children,order=_topology(feeder); Sbase=feeder.baseMVA
    Tev=Tev_override or EVENT["n_periods"]; Trec=Trec_override or EVENT.get("n_recovery",Tev)
    dt_h=(dt_override or EVENT["dt_min"])/60.0; T=Tev+Trec
    soc0=EVENT["soc0"]; eta_c=EVENT["eta_ch"]; eta_d=EVENT["eta_dis"]
    blim=scen["branch_limits_MVA"]; Ssub=scen["Ssub_MVA"]
    attacks=[]
    for g in range(0,min(Gamma,len(clusters))+1): attacks+=list(combinations(clusters,g))
    if only_attacks is not None:
        attacks=[tuple(a) for a in only_attacks]

    prob=pulp.LpProblem("v3",pulp.LpMinimize)
    # Certificate mode: replace the terminal readiness constraint by
    #   e_{b,T} >= lambda * s_ready * Ebar_b     for all b,
    # keeping EVERY other constraint identical to the planner. lambda>=1 is then
    # necessary and sufficient for feasibility of the readiness requirement in
    # this fixed-plan, fixed-scenario recourse problem.
    LAM = pulp.LpVariable("lam", -10, 10) if readiness_lambda else None
    y={b:pulp.LpVariable(f"y_{b}",cat="Binary") for b in cand}
    Pbar={b:pulp.LpVariable(f"Pbar_{b}",0,PMAX) for b in cand}
    Ebar={b:pulp.LpVariable(f"Ebar_{b}",0,EMAX) for b in cand}
    Cc={j:pulp.LpVariable(f"Cc_{j}",0) for j in clusters}
    for b in cand: prob+=Pbar[b]<=PMAX*y[b]; prob+=Ebar[b]<=EMAX*y[b]
    if max_sites is not None:
        prob+=pulp.lpSum(y[b] for b in cand)<=max_sites
    for j in clusters:
        hj=scen["clusters"][j]["P_cap"]-scen["clusters"][j]["P_ev0"]; prob+=Cc[j]<=hj
    if fix_plan is not None:
        # EXACT equality against plan_exact (full solver precision). Passing a
        # rounded plan_display here is a usage error and will legitimately
        # report infeasibility on tight constraints.
        if fix_plan.get("_rounded"):
            raise ValueError("fix_plan must be plan_exact, not rounded plan_display")
        for b in cand:
            prob += Pbar[b] == fix_plan["Pbar"].get(b,0.0)
            prob += Ebar[b] == fix_plan["Ebar"].get(b,0.0)
            prob += y[b] == fix_plan["y"].get(b,0)
        for j in clusters:
            prob += Cc[j] == fix_plan["Cc"].get(j,0.0)

    Cplan=(pulp.lpSum(COST["bess_site_kUSD_yr"]*y[b] for b in cand)
           +pulp.lpSum(COST["bess_power_kUSD_per_MW_yr"]*Pbar[b] for b in cand)
           +pulp.lpSum(COST["bess_energy_kUSD_per_MWh_yr"]*Ebar[b] for b in cand)
           +pulp.lpSum(COST["curt_kUSD_per_MW_yr"]*Cc[j] for j in clusters))

    traj={}; leg_curt_energy=[]; throughput=[]
    for ai,atk in enumerate(attacks):
        pdis={(b,t):pulp.LpVariable(f"pd_{ai}_{b}_{t}",0) for b in cand for t in range(T)}
        pch ={(b,t):pulp.LpVariable(f"pc_{ai}_{b}_{t}",0) for b in cand for t in range(T)}
        e   ={(b,t):pulp.LpVariable(f"e_{ai}_{b}_{t}",0) for b in cand for t in range(T+1)}
        # legitimate vs malicious excess served, curtail split, recovery catch-up
        srv_leg={(j,t):pulp.LpVariable(f"sl_{ai}_{j}_{t}",0) for j in clusters for t in range(T)}
        srv_cy ={(j,t):pulp.LpVariable(f"sc_{ai}_{j}_{t}",0) for j in clusters for t in range(T)}
        cur_leg={(j,t):pulp.LpVariable(f"kl_{ai}_{j}_{t}",0) for j in clusters for t in range(T)}
        prec   ={(j,t):pulp.LpVariable(f"pr_{ai}_{j}_{t}",0) for j in clusters for t in range(T)}
        d      ={(j,t):pulp.LpVariable(f"d_{ai}_{j}_{t}",0) for j in clusters for t in range(T+1)}

        for j in clusters:
            cl=scen["clusters"][j]; pleg=cl["P_ev0"]
            pcy = rho*(cl["P_cap"]-cl["P_ev0"]) if j in atk else 0.0
            locked = (j in atk) if arch=="A" else True   # who is uncontrollable in gap
            prob+=d[(j,0)]==0
            for t in range(T):
                if t<Tev:
                    prob+=prec[(j,t)]==0                       # no catch-up during event
                    # malicious excess present; may be curtailed unless locked in gap
                    prob+=srv_cy[(j,t)]<=pcy
                    prob+=srv_leg[(j,t)]<=pleg
                    prob+=srv_leg[(j,t)]==pleg-cur_leg[(j,t)]  # legit curtail accrues backlog
                    if t<latency and locked:
                        # compromised & uncontrollable: full commanded flows
                        prob+=srv_cy[(j,t)]==pcy
                        prob+=cur_leg[(j,t)]==0
                    else:
                        prob+=cur_leg[(j,t)]<=Cc[j]            # contracted curtailment
                        prob+=(pcy-srv_cy[(j,t)])<=Cc[j]       # excess removal also uses contract
                        prob+=cur_leg[(j,t)]+(pcy-srv_cy[(j,t)])<=Cc[j]
                else:
                    prob+=srv_cy[(j,t)]==0                     # attack over
                    prob+=cur_leg[(j,t)]==0
                    prob+=srv_leg[(j,t)]==pleg+prec[(j,t)]     # nominal + catch-up
                    prob+=prec[(j,t)]<=cl["P_cap"]-pleg
                prob+=srv_leg[(j,t)]+srv_cy[(j,t)]<=cl["P_cap"]
                # backlog dynamics (equality): grows with legit shortfall, shrinks with catch-up
                if no_backlog:
                    # ABLATION: deferred-energy dynamics disabled entirely, so no
                    # catch-up load competes for recovery-window branch capacity.
                    prob+=d[(j,t+1)]==0
                    prob+=prec[(j,t)]==0
                else:
                    prob+=d[(j,t+1)]==d[(j,t)]+(pleg-srv_leg[(j,t)])*dt_h
            if not no_backlog:
                prob+=d[(j,T)]<=1e-4                            # fully recovered
            leg_curt_energy.append(pulp.lpSum(cur_leg[(j,t)] for t in range(T)))

        for b in cand:
            prob+=e[(b,0)]==soc0*Ebar[b]*(1-avail_derate)
            for t in range(T):
                if t<Tev: prob+=pch[(b,t)]==0; prob+=pdis[(b,t)]<=Pbar[b]
                else: prob+=pdis[(b,t)]==0; prob+=pch[(b,t)]<=Pbar[b]*pch_recovery_multiplier
                prob+=e[(b,t+1)]==e[(b,t)]+eta_c*pch[(b,t)]*dt_h-pdis[(b,t)]*dt_h/eta_d
                prob+=e[(b,t)]<=Ebar[b]*(1-avail_derate)
            prob+=e[(b,T)]<=Ebar[b]*(1-avail_derate)
            if readiness_lambda:
                # plan is pinned by fix_plan, so Ebar_b is a CONSTANT here; using its
                # numeric value keeps lambda*Ebar linear.
                _Eb = fix_plan["Ebar"].get(b, 0.0) if fix_plan is not None else 0.0
                prob+=e[(b,T)]>=LAM*soc_ready*_Eb*(1-avail_derate)
            else:
                prob+=e[(b,T)]>=soc_ready*Ebar[b]*(1-avail_derate)   # readiness policy
            throughput.append(pulp.lpSum(pdis[(b,t)]+pch[(b,t)] for t in range(T)))

        clbus={scen["clusters"][j]["bus"]:j for j in clusters}; candset=set(cand)
        netvars={}
        for t in range(T):
            P={k:pulp.LpVariable(f"P_{ai}_{k}_{t}") for k in range(feeder.nbr) if feeder.base_closed[k]}
            Q={k:pulp.LpVariable(f"Q_{ai}_{k}_{t}") for k in range(feeder.nbr) if feeder.base_closed[k]}
            v={i:pulp.LpVariable(f"v_{ai}_{i}_{t}",(LIMITS["Vmin"]-voltage_relax)**2,(LIMITS["Vmax"]+voltage_relax)**2) for i in range(feeder.n)}
            prob+=v[feeder.slack]==LIMITS["Vslack"]**2
            for i in range(feeder.n):
                if i==feeder.slack: continue
                kin=parent_br[i]; cP=pulp.lpSum(P[kk] for (_,kk) in children[i]); cQ=pulp.lpSum(Q[kk] for (_,kk) in children[i])
                pinj=-feeder.Pd[i]; qinj=-feeder.Qd[i]
                if i in candset: pinj=pinj+pdis[(i,t)]-pch[(i,t)]
                if i in clbus:
                    j=clbus[i]; s=srv_leg[(j,t)]+srv_cy[(j,t)]; qphi=scen["clusters"][j]["tan_phi"]
                    pinj=pinj-s; qinj=qinj-s*qphi
                prob+=P[kin]==cP-pinj; prob+=Q[kin]==cQ-qinj
                prob+=v[i]==v[parent[i]]-2*(feeder.r_pu[kin]*P[kin]+feeder.x_pu[kin]*Q[kin])/Sbase
            _bm = branch_event_multiplier if t < Tev else branch_recovery_multiplier
            for k in P: _octagon(prob,P[k],Q[k],AC_MARGIN*blim.get(k,10.0)*_bm)
            head=[kk for (_,kk) in children[feeder.slack]]
            Ph=pulp.lpSum(P[kk] for kk in head); Qh=pulp.lpSum(Q[kk] for kk in head)
            _octagon(prob,Ph,Qh,AC_MARGIN*Ssub)
            netvars[t]={"P":P,"Q":Q,"v":v}
        traj[atk]={"pdis":pdis,"pch":pch,"e":e,"srv_leg":srv_leg,"srv_cy":srv_cy,
                   "cur_leg":cur_leg,"prec":prec,"d":d,"netvars":netvars}
    return prob,Cplan,dict(y=y,Pbar=Pbar,Ebar=Ebar,Cc=Cc,lam=LAM),traj,attacks,T,\
           pulp.lpSum(leg_curt_energy),pulp.lpSum(throughput)


def solve_v3(feeder,scen,rho,Gamma,latency=0,arch="A",soc_ready=None,avail_derate=0.0,
             lex=True,return_traj=False,**kw):
    soc_ready=EVENT["soc_terminal_min"] if soc_ready is None else soc_ready
    prob,Cplan,V,traj,attacks,T,legE,thru=_build(feeder,scen,rho,Gamma,latency,arch,soc_ready,avail_derate,**kw)
    prob+=Cplan
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    st=pulp.LpStatus[prob.status]
    if st!="Optimal": return {"status":st,"feasible":False,"n_attacks":len(attacks),"arch":arch,"latency":latency}
    Cstar=pulp.value(Cplan)
    if lex:
        # TRUE lexicographic pass 2: RECOURSE-ONLY. Persist the pass-1 first-stage
        # solution at full precision and pin EVERY first-stage variable exactly to
        # it (not merely a cost cap), then minimise the physical recourse metric.
        y1,P1,E1,C1=V["y"],V["Pbar"],V["Ebar"],V["Cc"]
        pass1_exact={"y":{b:int(round(y1[b].value() or 0)) for b in P1},
                     "Pbar":{b:(P1[b].value() or 0.0) for b in P1},
                     "Ebar":{b:(E1[b].value() or 0.0) for b in E1},
                     "Cc":{j:(C1[j].value() or 0.0) for j in C1}}
        prob2,Cplan2,V2,traj2,attacks2,T2,legE2,thru2=_build(
            feeder,scen,rho,Gamma,latency,arch,soc_ready,avail_derate,
            fix_plan=pass1_exact,**kw)
        prob2+=1000*legE2+thru2
        prob2.solve(pulp.PULP_CBC_CMD(msg=0))
        if pulp.LpStatus[prob2.status]=="Optimal":
            V,traj,attacks,T=V2,traj2,attacks2,T2
    y,Pbar,Ebar,Cc=V["y"],V["Pbar"],V["Ebar"],V["Cc"]
    # EXACT plan at full solver precision - the ONLY object used for fixed-plan
    # replay. Never replay rounded publication values (that caused the 4dp
    # rounding bug where a plan was infeasible against itself).
    plan_exact={"y":{b:int(round(y[b].value() or 0)) for b in Pbar},
          "Pbar":{b:(Pbar[b].value() or 0.0) for b in Pbar if (Pbar[b].value() or 0)>1e-9},
          "Ebar":{b:(Ebar[b].value() or 0.0) for b in Ebar if (Ebar[b].value() or 0)>1e-9},
          "Cc":{j:(Cc[j].value() or 0.0) for j in Cc if (Cc[j].value() or 0)>1e-9}}
    # DISPLAY plan - rounded, for publication/reporting only.
    plan_display={"y":dict(plan_exact["y"]),
          "Pbar":{b:round(v,4) for b,v in plan_exact["Pbar"].items() if v>1e-6},
          "Ebar":{b:round(v,4) for b,v in plan_exact["Ebar"].items() if v>1e-6},
          "Cc":{j:round(v,4) for j,v in plan_exact["Cc"].items() if v>1e-6}}
    out={"status":st,"feasible":True,"cost":round(Cstar,4),"cost_exact":Cstar,
         "plan":plan_display,"plan_display":plan_display,"plan_exact":plan_exact,
         "arch":arch,"latency":latency,"n_attacks":len(attacks),"T":T,"soc_ready":soc_ready}
    if return_traj:
        cand=list(Pbar.keys()); clusters=list(scen["clusters"].keys()); tr={}
        for atk in traj:
            d=traj[atk]
            tr[str(atk)]={
              "pdis":{f"{b}_{t}":round(d["pdis"][(b,t)].value() or 0,5) for b in cand for t in range(T)},
              "pch":{f"{b}_{t}":round(d["pch"][(b,t)].value() or 0,5) for b in cand for t in range(T)},
              "srv":{f"{j}_{t}":round((d["srv_leg"][(j,t)].value() or 0)+(d["srv_cy"][(j,t)].value() or 0),5) for j in clusters for t in range(T)},
              "e":{f"{b}_{t}":round(d["e"][(b,t)].value() or 0,5) for b in cand for t in range(T+1)},
              "d":{f"{j}_{t}":round(d["d"][(j,t)].value() or 0,5) for j in clusters for t in range(T+1)},
              "d_final":{j:round(d["d"][(j,T)].value() or 0,6) for j in clusters},
              "d_peak":{j:round(max((d["d"][(j,t)].value() or 0) for t in range(T+1)),6) for j in clusters}}
        out["traj"]=tr
    return out
