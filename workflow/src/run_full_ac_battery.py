"""
run_full_ac_battery.py
Complete nonlinear AC certification of EVERY plan that will appear in the
abstract, main tables, figures, or conclusion.

Cases (both feeders where applicable):
  - all primary latency points (0,5,10,15,20,25 min)
  - readiness boundaries (0.2, 0.5, 0.8; 0.9 where feasible)
  - recovery-window boundaries (15, 30, 60, 120 min)
  - branch-rating boundaries (alpha = 1.2, 1.6, 2.0)
  - distributed vs centralized ablations
  - cost extremes (cheap/expensive curtailment and BESS)
  - OOS boundaries (Gamma=3,4 fixed-plan replays)
  - event-duration non-monotonic point (Tev=15 min)
Every attack subset x every timestep is checked for: convergence, finiteness,
Vmin, Vmax, per-branch apparent power, substation apparent power.
"""
import json, sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from build_scenario import derive_branch_limits
from scenario import evcs_scenario, EVENT, CFG
import robust_planner_v3 as rp
from ac_certify_v3 import certify


def cert_case(f, scen, label, results, **kw):
    traj_kw = dict(kw); traj_kw["return_traj"] = True
    r = rp.solve_v3(f, scen, 1.0, kw.pop("Gamma", 2), **{k: v for k, v in traj_kw.items()
                                                          if k not in ("Gamma",)})
    if not r["feasible"]:
        results[label] = {"feasible": False, "status": r["status"]}
        print(f"  {label:44s} INFEASIBLE")
        return
    c = certify(f, scen, r)
    results[label] = {"feasible": True, "cost": r["cost"],
                      "P": round(sum(r["plan"]["Pbar"].values()), 3),
                      "E": round(sum(r["plan"]["Ebar"].values()), 3),
                      "ac_checked_points": c["checked"], "hard_violations": c["hard_violations"],
                      "worst_Vmin": c["worst_Vmin"], "max_branchS_over": c["max_branchS_over_frac"],
                      "nonconverged": c["nonconverged"]}
    o = results[label]
    print(f"  {label:44s} viol={o['hard_violations']:>2} Vmin={o['worst_Vmin']} "
          f"pts={o['ac_checked_points']} E={o['E']}")


if __name__ == "__main__":
    raise SystemExit("superseded: run src/run_ac_resumable.py ac_certification_full (checkpointed); this module is kept as a library")
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    BASE_EVENT = dict(EVENT); BASE_COST = dict(rp.COST)
    out = {}

    for f in (f33, f69):
        scen = evcs_scenario(f)
        res = {}
        print(f"=== {f.name}: primary latency points ===")
        for lat in (0, 1, 2, 3, 4, 5):
            cert_case(f, scen, f"latency_{lat*5}min", res, latency=lat, arch="A",
                      lex=False, soc_ready=0.2)
        print(f"=== {f.name}: readiness boundaries (latency=10min) ===")
        for sr in (0.2, 0.5, 0.8, 0.9):
            cert_case(f, scen, f"readiness_{sr}", res, latency=2, arch="A",
                      lex=False, soc_ready=sr)
        print(f"=== {f.name}: latency architecture B ===")
        cert_case(f, scen, "archB_latency_10min", res, latency=2, arch="B",
                  lex=False, soc_ready=0.2)
        out[f.name] = res

    # ---- 33-bus only: recovery windows, branch ratings, cost extremes, Tev ----
    scen = evcs_scenario(f33); res = out["IEEE33"]
    print("=== IEEE33: recovery-window boundaries (s_ready=0.8) ===")
    for trec in (15, 30, 60, 120):
        EVENT["n_recovery"] = trec // 5
        cert_case(f33, scen, f"recovery_{trec}min_ready0.8", res, latency=2, arch="A",
                  lex=False, soc_ready=0.8)
    for k in BASE_EVENT: EVENT[k] = BASE_EVENT[k]

    print("=== IEEE33: event-duration non-monotonic point ===")
    EVENT["n_periods"] = 3
    cert_case(f33, scen, "event_15min_nonmonotonic", res, latency=2, arch="A",
              lex=False, soc_ready=0.2)
    for k in BASE_EVENT: EVENT[k] = BASE_EVENT[k]

    print("=== IEEE33: branch-rating boundaries ===")
    tan_phi = scen["clusters"]["C1"]["tan_phi"]
    cbus = [c["bus"] for c in scen["clusters"].values()]
    pev = np.array([c["P_ev0"] for c in scen["clusters"].values()])
    raw = derive_branch_limits(f33, cbus, pev, tan_phi, CFG["electrical"]["Vslack_pu"], 0.0)
    for alpha in (1.2, 1.6, 2.0):
        sc = dict(scen); sc["branch_limits_MVA"] = {k: v*alpha for k, v in raw.items()}
        r = rp.solve_v3(f33, sc, 1.0, 2, latency=2, arch="A", lex=False,
                        soc_ready=0.2, return_traj=True)
        if r["feasible"]:
            c = certify(f33, sc, r)
            res[f"branch_alpha_{alpha}"] = {"feasible": True, "cost": r["cost"],
                "E": round(sum(r["plan"]["Ebar"].values()), 3),
                "ac_checked_points": c["checked"], "hard_violations": c["hard_violations"],
                "worst_Vmin": c["worst_Vmin"], "max_branchS_over": c["max_branchS_over_frac"]}
            print(f"  branch_alpha_{alpha:<30} viol={c['hard_violations']:>2} "
                  f"Vmin={c['worst_Vmin']} pts={c['checked']}")

    print("=== IEEE33: cost extremes ===")
    for name, mult in (("cheap_curt", {"curt_kUSD_per_MW_yr": 0.5}),
                       ("expensive_curt", {"curt_kUSD_per_MW_yr": 4.0}),
                       ("cheap_bess", {"bess_power_kUSD_per_MW_yr": 0.5,
                                       "bess_energy_kUSD_per_MWh_yr": 0.5}),
                       ("expensive_bess", {"bess_power_kUSD_per_MW_yr": 2.0,
                                           "bess_energy_kUSD_per_MWh_yr": 2.0})):
        rp.COST = dict(BASE_COST)
        for k, m in mult.items(): rp.COST[k] = BASE_COST[k]*m
        cert_case(f33, scen, f"cost_{name}", res, latency=2, arch="A",
                  lex=False, soc_ready=0.2)
    rp.COST = dict(BASE_COST)

    print("=== IEEE33: OOS fixed-plan replays (Gamma=3,4) ===")
    base = rp.solve_v3(f33, scen, 1.0, 2, latency=2, arch="A", lex=False, soc_ready=0.2)
    for G in (3, 4):
        r = rp.solve_v3(f33, scen, 1.0, G, latency=2, arch="A", fix_plan=base["plan_exact"],
                        lex=False, soc_ready=0.2, return_traj=True)
        if r["feasible"]:
            c = certify(f33, scen, r)
            res[f"oos_replay_Gamma{G}"] = {"feasible": True,
                "ac_checked_points": c["checked"], "hard_violations": c["hard_violations"],
                "worst_Vmin": c["worst_Vmin"]}
            print(f"  oos_replay_Gamma{G:<28} viol={c['hard_violations']:>2} "
                  f"Vmin={c['worst_Vmin']} pts={c['checked']}")
        else:
            res[f"oos_replay_Gamma{G}"] = {"feasible": False}

    # summary
    tot_pts = tot_viol = 0
    for fk, fv in out.items():
        for k, v in fv.items():
            if v.get("feasible"):
                tot_pts += v.get("ac_checked_points", 0)
                tot_viol += v.get("hard_violations", 0)
    import hashlib, datetime
    def _sha(p):
        return hashlib.sha256(open(p,"rb").read()).hexdigest()[:16]
    _root=os.path.abspath(os.path.join(os.path.dirname(__file__),".."))
    _gen=json.load(open(os.path.join(_root,"results","generated_scenario.json")))
    out["_provenance"]={"config_sha256":_gen["_config_sha256"][:16],
        "planner_sha256":_sha(os.path.join(_root,"src","robust_planner_v3.py")),
        "generator_script":"src/run_full_ac_battery.py",
        "generator_sha256":_sha(os.path.join(_root,"src","run_full_ac_battery.py")),
        "generated_at":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    out["_summary"] = {"total_operating_points_checked": tot_pts,
                       "total_hard_violations": tot_viol,
                       "tolerance": "Vmin/Vmax 1e-3 pu; branch & substation S 1e-3 relative",
                       "ac_planning_margin": 0.99}
    print(f"\nTOTAL: {tot_pts} AC operating points checked, {tot_viol} hard violations")
    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/ac_certification_full.json", "w"), indent=2)
    print("wrote ../results/current/ac_certification_full.json")
