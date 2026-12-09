"""
run_global_sweep.py
Globally reoptimised recovery-window sweep: the FULL planning problem is solved
from scratch (first-stage variables FREE) at every recovery duration. This is
distinct from the fixed-reference-plan lambda certificate and must never be
inferred from it.
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def global_sweep(feeder, scen, trec_minutes, s_ready=0.9, latency=2, label=""):
    prev = EVENT.get("n_recovery"); rows = []
    try:
        for tm in trec_minutes:
            EVENT["n_recovery"] = tm // 5
            r = rp.solve_v3(feeder, scen, 1.0, 2, latency=latency, arch="A",
                            lex=False, soc_ready=s_ready)
            if r["feasible"]:
                pe = r["plan_exact"]
                rows.append({"Trec_min": tm, "global_planning_feasible": True,
                             "P": round(sum(pe["Pbar"].values()), 4),
                             "E": round(sum(pe["Ebar"].values()), 4),
                             "C": round(sum(pe["Cc"].values()), 4),
                             "cost": r["cost"],
                             "sites": [b for b, v in pe["y"].items() if v]})
            else:
                rows.append({"Trec_min": tm, "global_planning_feasible": False})
            print(f"  {label}Trec={tm:>3}min global_feasible={rows[-1]['global_planning_feasible']}")
    finally:
        if prev is not None: EVENT["n_recovery"] = prev
    return rows


def boundary(rows):
    f = [r["Trec_min"] for r in rows if r["global_planning_feasible"]]
    return min(f) if f else None


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    s33, s69 = evcs_scenario(f33), evcs_scenario(f69)
    print("=== IEEE33 global sweep ===")
    r33 = global_sweep(f33, s33, [30, 40, 45, 50, 55, 60])
    print("=== IEEE69 global sweep ===")
    r69 = global_sweep(f69, s69, [60, 65, 70, 75, 80, 85, 90])
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    # fixed-plan boundaries are READ from the canonical certificate artifact,
    # never hard-coded here.
    cert = json.load(open(os.path.join(ROOT, "results", "current", "recovery_certificate.json")))
    fp33 = cert["IEEE33"]["fixed_plan_boundary_min"]
    fp69 = cert["IEEE69"]["fixed_plan_boundary_min"]
    out = {"grid_resolution_min": 5,
           "IEEE33": {"global_sweep": r33, "global_boundary_min": boundary(r33),
                      "fixed_reference_plan_boundary_min": fp33,
                      "resizing_shifts_boundary": boundary(r33) != fp33},
           "IEEE69": {"global_sweep": r69, "global_boundary_min": boundary(r69),
                      "fixed_reference_plan_boundary_min": fp69,
                      "resizing_shifts_boundary": boundary(r69) != fp69},
           "_provenance": {"config_sha256": gen["_config_sha256"][:16],
                           "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                           "generator_script": "src/run_global_sweep.py",
                           "generator_sha256": sha(os.path.join(ROOT, "src", "run_global_sweep.py")),
                           "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}}
    json.dump(out, open(os.path.join(ROOT, "results", "current", "global_recovery_sweep.json"), "w"), indent=2)
    print("wrote global_recovery_sweep.json")
