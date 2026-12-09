"""
run_ac_resumable.py <artifact>
Checkpointed generators for the two nonlinear AC artifacts cited by the manuscript.
  ac_single_site_audit_v2 : every non-slack bus x every size-Gamma disturbance subset,
                            scenario-dependent single-site injection in [0, 50] MW with
                            coarse scan plus adaptive refinement (best_injection).
  ac_certification_full   : AC certification of every planning case family, one task per case
                            (cert_case / certify), identical case list to the former battery.
Run the same command repeatedly until it prints COMPLETE.
"""
import os, sys
from itertools import combinations
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT, CFG
import robust_planner_v3 as rp
from resumable import Resumable, ROOT

F = dict(zip(("IEEE33", "IEEE69"), load_feeders(os.path.join(ROOT, "data"))))
SC = {k: evcs_scenario(v) for k, v in F.items()}
BASE_EVENT, BASE_COST = dict(EVENT), dict(rp.COST)


def restore():
    rp.COST = dict(BASE_COST)
    for k in BASE_EVENT: EVENT[k] = BASE_EVENT[k]


def single_site():
    from run_ac_single_site_audit_v2 import best_injection
    R = Resumable("ac_single_site_audit_v2", "src/run_ac_resumable.py",
                  extra_deps=["src/run_ac_single_site_audit_v2.py", "src/resumable.py"])
    subs = {fk: list(combinations(list(SC[fk]["clusters"]), min(2, len(SC[fk]["clusters"])))) for fk in F}
    buses = {fk: [b for b in range(F[fk].n) if b != F[fk].slack] for fk in F}

    def bus_record(fk, b):
        rec, worst = {}, (-1e9, None, None)
        for s in subs[fk]:
            m, P, bind = best_injection(F[fk], SC[fk], b, s)
            rec["+".join(s)] = {"min_violation_margin": round(float(m), 6), "best_injection_MW": round(P, 4),
                                "binding": bind, "feasible": bool(m <= 0)}
            if m > worst[0]: worst = (m, "+".join(s), bind)
        return {"viable_single_site": all(v["feasible"] for v in rec.values()), "subsets": rec,
                "worst_subset": worst[1], "worst_min_violation_margin": round(float(worst[0]), 6),
                "worst_binding_constraint": worst[2]}

    tasks = [(f"{fk}|{b}", (lambda fk=fk, b=b: bus_record(fk, b))) for fk in F for b in buses[fk]]
    if R.run(tasks):
        out = {}
        for fk in F:
            pb = {str(b): R.get(f"{fk}|{b}") for b in buses[fk]}
            viable = [int(b) for b, v in pb.items() if v["viable_single_site"]]
            best = min(pb, key=lambda k: pb[k]["worst_min_violation_margin"])
            out[fk] = {"semantics": "scenario-dependent recourse: a bus is viable iff EVERY subset admits SOME feasible injection",
                       "n_buses_tested": len(buses[fk]), "n_subsets": len(subs[fk]), "injection_range_MW": [0.0, 50.0],
                       "method": "coarse scan (0.5/2.0 MW) + adaptive ternary refinement to 1e-4 MW",
                       "viable_single_site_buses": viable, "any_single_bus_viable": bool(viable),
                       "least_violating_bus": best, "least_violating_bus_margin": pb[best]["worst_min_violation_margin"],
                       "least_violating_bus_binding": pb[best]["worst_binding_constraint"], "per_bus": pb}
        out["_verdict"] = ("no single site viable on either feeder under scenario-dependent recourse"
                           if not any(out[fk]["any_single_bus_viable"] for fk in F) else "a single site is viable")
        R.finalize(out, len(tasks))


def battery():
    from run_full_ac_battery import cert_case
    from build_scenario import derive_branch_limits
    from ac_certify_v3 import certify
    R = Resumable("ac_certification_full", "src/run_ac_resumable.py",
                  extra_deps=["src/run_full_ac_battery.py", "src/resumable.py"])

    def case(fk, label, event=None, cost=None, **kw):
        tmp = {}
        try:
            if event: EVENT.update(event)
            if cost: rp.COST.update({k: BASE_COST[k] * m for k, m in cost.items()})
            cert_case(F[fk], SC[fk], label, tmp, **kw)
        finally:
            restore()
        return tmp[label]

    def alpha_case(a):
        s = SC["IEEE33"]; cl = list(s["clusters"].values())
        raw = derive_branch_limits(F["IEEE33"], [c["bus"] for c in cl], np.array([c["P_ev0"] for c in cl]),
                                   cl[0]["tan_phi"], CFG["electrical"]["Vslack_pu"], 0.0)
        sc = dict(s); sc["branch_limits_MVA"] = {k: v * a for k, v in raw.items()}
        r = rp.solve_v3(F["IEEE33"], sc, 1.0, 2, latency=2, arch="A", lex=False, soc_ready=0.2, return_traj=True)
        if not r["feasible"]: return {"feasible": False}
        c = certify(F["IEEE33"], sc, r)
        return {"feasible": True, "cost": r["cost"], "E": round(sum(r["plan"]["Ebar"].values()), 3),
                "ac_checked_points": c["checked"], "hard_violations": c["hard_violations"],
                "worst_Vmin": c["worst_Vmin"], "max_branchS_over": c["max_branchS_over_frac"]}

    def oos_case(G):
        base = rp.solve_v3(F["IEEE33"], SC["IEEE33"], 1.0, 2, latency=2, arch="A", lex=False, soc_ready=0.2)
        r = rp.solve_v3(F["IEEE33"], SC["IEEE33"], 1.0, G, latency=2, arch="A", fix_plan=base["plan_exact"],
                        lex=False, soc_ready=0.2, return_traj=True)
        if not r["feasible"]: return {"feasible": False}
        c = certify(F["IEEE33"], SC["IEEE33"], r)
        return {"feasible": True, "ac_checked_points": c["checked"], "hard_violations": c["hard_violations"],
                "worst_Vmin": c["worst_Vmin"]}

    tasks = []
    for fk in F:
        tasks += [(f"{fk}|latency_{l*5}min", (lambda fk=fk, l=l: case(fk, f"latency_{l*5}min", latency=l, arch="A", lex=False, soc_ready=0.2))) for l in range(6)]
        tasks += [(f"{fk}|readiness_{sr}", (lambda fk=fk, sr=sr: case(fk, f"readiness_{sr}", latency=2, arch="A", lex=False, soc_ready=sr))) for sr in (0.2, 0.5, 0.8, 0.9)]
        tasks += [(f"{fk}|archB_latency_10min", (lambda fk=fk: case(fk, "archB_latency_10min", latency=2, arch="B", lex=False, soc_ready=0.2)))]
    tasks += [(f"IEEE33|recovery_{t}min_ready0.8", (lambda t=t: case("IEEE33", f"recovery_{t}min_ready0.8", event={"n_recovery": t // 5},
               latency=2, arch="A", lex=False, soc_ready=0.8))) for t in (15, 30, 60, 120)]
    tasks += [("IEEE33|event_15min_nonmonotonic", (lambda: case("IEEE33", "event_15min_nonmonotonic", event={"n_periods": 3},
               latency=2, arch="A", lex=False, soc_ready=0.2)))]
    tasks += [(f"IEEE33|branch_alpha_{a}", (lambda a=a: alpha_case(a))) for a in (1.2, 1.6, 2.0)]
    for nm, mult in (("cheap_curt", {"curt_kUSD_per_MW_yr": 0.5}), ("expensive_curt", {"curt_kUSD_per_MW_yr": 4.0}),
                     ("cheap_bess", {"bess_power_kUSD_per_MW_yr": 0.5, "bess_energy_kUSD_per_MWh_yr": 0.5}),
                     ("expensive_bess", {"bess_power_kUSD_per_MW_yr": 2.0, "bess_energy_kUSD_per_MWh_yr": 2.0})):
        tasks += [(f"IEEE33|cost_{nm}", (lambda nm=nm, mult=mult: case("IEEE33", f"cost_{nm}", cost=mult, latency=2, arch="A", lex=False, soc_ready=0.2)))]
    tasks += [(f"IEEE33|oos_replay_Gamma{G}", (lambda G=G: oos_case(G))) for G in (3, 4)]
    if R.run(tasks):
        out = {fk: {} for fk in F}
        for k, _ in tasks:
            fk, label = k.split("|", 1); out[fk][label] = R.get(k)
        pts = sum(v.get("ac_checked_points", 0) for fk in F for v in out[fk].values() if v.get("feasible"))
        vio = sum(v.get("hard_violations", 0) for fk in F for v in out[fk].values() if v.get("feasible"))
        out["_summary"] = {"total_operating_points_checked": pts, "total_hard_violations": vio,
                           "tolerance": "Vmin/Vmax 1e-3 pu; branch & substation S 1e-3 relative",
                           "ac_planning_margin": rp.AC_MARGIN}
        R.finalize(out, len(tasks))


if __name__ == "__main__":
    {"ac_single_site_audit_v2": single_site, "ac_certification_full": battery}[sys.argv[1]]()
