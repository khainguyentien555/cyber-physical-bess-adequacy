"""
run_global_mechanism_ablation.py
GLOBAL (first-stage FREE) mechanism ablations at the recovery-limited point.
Determines whether the fixed-plan lambda-certificate discrimination survives at
the planning level. Conclusions may NOT be transferred from the fixed-plan
diagnostic without this test.
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]

CASES = [("baseline",              None,                 {}),
         ("zero_backlog",          None,                 {"no_backlog": True}),
         ("voltage_relax_0.10pu",  None,                 {"voltage_relax": 0.10}),
         ("substation_x10",        {"substation": 10.0}, {}),
         ("recovery_pch_x10",      None,                 {"pch_recovery_multiplier": 10.0}),
         ("branch_EVENT_only_x10", None,                 {"branch_event_multiplier": 10.0}),
         ("branch_RECOVERY_only_x10", None,              {"branch_recovery_multiplier": 10.0}),
         ("branch_BOTH_x10",       None,                 {"branch_event_multiplier": 10.0,
                                                          "branch_recovery_multiplier": 10.0})]


def run_case(feeder, scen, Trec_min, s_ready, relax, kw):
    sc = dict(scen)
    if relax and "substation" in relax:
        sc["Ssub_MVA"] = scen["Ssub_MVA"] * relax["substation"]
    prev = EVENT.get("n_recovery")
    try:
        EVENT["n_recovery"] = Trec_min // 5
        r = rp.solve_v3(feeder, sc, 1.0, 2, latency=2, arch="A", lex=False,
                        soc_ready=s_ready, **kw)
        d = {"global_planning_feasible": bool(r["feasible"]), "status": r["status"]}
        if r["feasible"]:
            pe = r["plan_exact"]
            d.update(P=round(sum(pe["Pbar"].values()), 4), E=round(sum(pe["Ebar"].values()), 4),
                     C=round(sum(pe["Cc"].values()), 4), cost=r["cost"],
                     sites=[b for b, v in pe["y"].items() if v],
                     first_stage_exact={"Pbar": {str(k): repr(v) for k, v in pe["Pbar"].items()},
                                        "Ebar": {str(k): repr(v) for k, v in pe["Ebar"].items()},
                                        "Cc": {k: repr(v) for k, v in pe["Cc"].items()}})
        return d
    finally:
        if prev is not None: EVENT["n_recovery"] = prev


def ablate(feeder, scen, Trec_min=30, s_ready=0.9):
    out = {}
    for nm, relax, kw in CASES:
        out[nm] = run_case(feeder, scen, Trec_min, s_ready, relax, kw)
        f = out[nm]["global_planning_feasible"]
        print(f"  {nm:26s} global_feasible={f}" + (f"  cost={out[nm]['cost']}" if f else ""))
    return out


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, _ = load_feeders(d)
    s33 = evcs_scenario(f33)
    print("=== IEEE33 GLOBAL mechanism ablation (Trec=30 min, s_ready=0.9, first stage FREE) ===")
    res = ablate(f33, s33, 30, 0.9)
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    out = {"IEEE33": {"Trec_min": 30, "s_ready": 0.9, "latency_min": 10, "Gamma": 2,
                      "first_stage": "FREE (full planning problem re-solved per case)",
                      "ablation": res},
           "_provenance": {"config_sha256": gen["_config_sha256"][:16],
                           "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                           "generator_script": "src/run_global_mechanism_ablation.py",
                           "generator_sha256": sha(os.path.join(ROOT, "src", "run_global_mechanism_ablation.py")),
                           "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}}
    json.dump(out, open(os.path.join(ROOT, "results", "current", "global_mechanism_ablation.json"), "w"), indent=2)
    print("wrote global_mechanism_ablation.json")
