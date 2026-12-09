"""
run_eic_supplementary.py
Two reviewer-critical checks that the manuscript previously lacked, plus the
branch-loading data used by the spatial figure.

(A) Latency-agnostic / latency-misestimating benchmark. A plan designed for an
    assumed latency tau_d is replayed (first stage pinned exactly) under the true
    latency tau. This is what a conventional planner that assumes instantaneous
    corrective control would install, and whether it survives.
(B) Rating-dependence of the recovery boundary. The synthetic branch limits are
    scaled uniformly by m, and the GLOBAL (first stage free) minimum recovery
    horizon at s_ready=0.9 is re-located on the 5-min grid.
(C) Branch loading of the exact boundary trajectory (IEEE33, Trec=60, s_ready=0.9,
    worst scenario) for spatial display. Diagnostic only.
"""
import json, os, sys, hashlib, datetime, copy
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp
from recovery_certificate import worst_lambda, lambda_for_scenario

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
def tot(d): return round(sum(d.values()), 4)


def benchmark(f, scen, design_lat=(0, 1, 2), true_lat=(0, 1, 2, 3), s_ready=0.2):
    rows = []
    for ld in design_lat:
        d = rp.solve_v3(f, scen, 1.0, 2, latency=ld, arch="A", lex=False, soc_ready=s_ready)
        pe = d["plan_exact"]
        for lt in true_lat:
            r = rp.solve_v3(f, scen, 1.0, 2, latency=lt, arch="A", lex=False,
                            soc_ready=s_ready, fix_plan=pe)
            need = rp.solve_v3(f, scen, 1.0, 2, latency=lt, arch="A", lex=False,
                               soc_ready=s_ready)
            rows.append({"design_tau_min": ld*5, "true_tau_min": lt*5,
                         "design_P": tot(pe["Pbar"]), "design_E": tot(pe["Ebar"]),
                         "design_C": tot(pe["Cc"]),
                         "replay_feasible": bool(r["feasible"]),
                         "required_E_at_true_tau": tot(need["plan_exact"]["Ebar"]) if need["feasible"] else None})
            print(f"  design tau={ld*5:2d} -> true tau={lt*5:2d}: "
                  f"{'FEASIBLE' if r['feasible'] else 'INFEASIBLE'}  (design E={tot(pe['Ebar'])})")
    return rows


def boundary_under_rating(f, scen, m, grid, s_ready=0.9):
    sc = copy.deepcopy(scen)
    sc["branch_limits_MVA"] = {k: v*m for k, v in scen["branch_limits_MVA"].items()}
    prev = EVENT["n_recovery"]; out = []
    try:
        for tm in grid:
            EVENT["n_recovery"] = tm // 5
            r = rp.solve_v3(f, sc, 1.0, 2, latency=2, arch="A", lex=False, soc_ready=s_ready)
            out.append({"Trec_min": tm, "global_feasible": bool(r["feasible"]),
                        "E": tot(r["plan_exact"]["Ebar"]) if r["feasible"] else None})
    finally:
        EVENT["n_recovery"] = prev
    feas = [o["Trec_min"] for o in out if o["global_feasible"]]
    b = min(feas) if feas else None
    print(f"  rating x{m}: boundary = {b} min  " +
          " ".join(f"{o['Trec_min']}:{'F' if o['global_feasible'] else '-'}" for o in out))
    return {"multiplier": m, "rows": out, "boundary_min": b,
            "below_boundary_tested_infeasible": (b is not None and (b-5) in
                                                 [o["Trec_min"] for o in out if not o["global_feasible"]])}


def branch_loading(f, scen):
    prev = EVENT["n_recovery"]; EVENT["n_recovery"] = 12
    try:
        pe = rp.solve_v3(f, scen, 1.0, 2, latency=2, arch="A", lex=True, soc_ready=0.9)["plan_exact"]
        w, ws, _ = worst_lambda(f, scen, pe, 12, 0.9)
        lam, st, ex = lambda_for_scenario(f, scen, pe, ws, 12, 0.9, return_exact_traj=True)
    finally:
        EVENT["n_recovery"] = prev
    T, Tev = ex["T"], ex["Tev"]; lim = scen["branch_limits_MVA"]
    util = {}
    for k in range(f.nbr):
        if not f.base_closed[k]: continue
        s = [np.hypot(ex["P_exact"].get(f"{k}_{t}", 0.0), ex["Q_exact"].get(f"{k}_{t}", 0.0))
             / (rp.AC_MARGIN*lim.get(k, 10.0)) for t in range(T)]
        util[str(k)] = {"event_max": round(max(s[:Tev]), 5), "recovery_max": round(max(s[Tev:]), 5),
                        "from": int(f.br_from[k]), "to": int(f.br_to[k])}
    ev = max(util, key=lambda k: util[k]["event_max"]); rc = max(util, key=lambda k: util[k]["recovery_max"])
    print(f"  representative max event loading: branch {ev} ({util[ev]['event_max']}); "
          f"recovery: branch {rc} ({util[rc]['recovery_max']})")
    return {"worst_scenario": str(ws), "lambda": round(lam, 6),
            "sites": {str(b): {"P": round(pe['Pbar'][b], 4), "E": round(pe['Ebar'][b], 4)} for b in pe["Pbar"]},
            "branch_utilisation": util,
            "representative_event_branch": ev, "representative_recovery_branch": rc,
            "note": "representative trajectory on a possibly degenerate face; not a uniqueness claim"}


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, _ = load_feeders(d); s33 = evcs_scenario(f33)
    print("(A) latency-misestimation benchmark, IEEE33, s_ready=0.2")
    A = benchmark(f33, s33)
    print("(B) rating dependence of the global recovery boundary, IEEE33, s_ready=0.9")
    B = [boundary_under_rating(f33, s33, m, g) for m, g in
         ((0.9, [80, 85, 90, 95, 100, 105, 110, 115, 120]), (1.0, [55, 60]), (1.1, [35, 40, 45, 50, 55, 60]))]
    print("(C) branch loading of the exact boundary trajectory")
    C = branch_loading(f33, s33)
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    out = {"A_latency_benchmark": A, "B_rating_dependence": B, "C_boundary_branch_loading": C,
           "_provenance": {"config_sha256": gen["_config_sha256"][:16],
                           "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                           "generator_script": "src/run_eic_supplementary.py",
                           "generator_sha256": sha(os.path.join(ROOT, "src", "run_eic_supplementary.py")),
                           "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}}
    json.dump(out, open(os.path.join(ROOT, "results", "current", "eic_supplementary.json"), "w"), indent=2)
    print("wrote eic_supplementary.json")
