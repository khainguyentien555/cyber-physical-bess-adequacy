"""
run_lambda_curves.py <feeder>   (feeder in {IEEE33, IEEE69})
Fixed-reference-plan certificate curve lambda*(T_rec) on the full 5-min grid,
using the shared joint certificate (recovery_certificate.worst_lambda). Writes
results/current/lambda_curve_<feeder>.json. Used by Fig. 4(a).
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario
from recovery_certificate import worst_lambda
import run_recovery_certificate as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
GRID = {"IEEE33": ([30, 35, 40, 45, 50, 55, 60, 65], 12),
        "IEEE69": ([30, 40, 50, 60, 65, 70, 75, 80], 24)}

if __name__ == "__main__":
    fk = sys.argv[1]; d = sys.argv[2] if len(sys.argv) > 2 else "../data"
    f33, f69 = load_feeders(d); f = f33 if fk == "IEEE33" else f69
    scen = evcs_scenario(f); grid, design = GRID[fk]
    pe = G.reference_plan(f, scen, design, 0.9)
    rows = []
    for tm in grid:
        w, ws, _ = worst_lambda(f, scen, pe, tm // 5, 0.9)
        rows.append({"Trec_min": tm, "worst_lambda": round(w, 6), "worst_scenario": str(ws)})
        print(f"  {fk} Trec={tm}: lambda*={w:.4f}")
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    out = {"feeder": fk, "s_ready": 0.9, "latency_min": 10,
           "reference_plan_design_Trec_min": design*5, "reference_plan_hash": G.plan_hash(pe),
           "curve": rows,
           "_provenance": {"config_sha256": gen["_config_sha256"][:16],
                           "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                           "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
                           "generator_script": "src/run_lambda_curves.py",
                           "generator_sha256": sha(os.path.join(ROOT, "src", "run_lambda_curves.py")),
                           "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}}
    json.dump(out, open(os.path.join(ROOT, "results", "current", f"lambda_curve_{fk}.json"), "w"), indent=2)
    print("wrote", f"lambda_curve_{fk}.json")
