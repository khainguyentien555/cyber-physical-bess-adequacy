"""Global (first-stage FREE) mechanism ablation: only branch-thermal relaxations
may restore global planning feasibility. Guards against transferring a
'nonbinding' conclusion from the fixed-plan diagnostic without this evidence."""
import os, json

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    p = os.path.join(root, "results", "current", "global_mechanism_ablation.json")
    assert os.path.exists(p), "run src/run_global_mechanism_ablation.py first"
    a = json.load(open(p))["IEEE33"]["ablation"]
    problems = []
    NONTHERMAL = ["baseline", "zero_backlog", "voltage_relax_0.10pu",
                  "substation_x10", "recovery_pch_x10"]
    THERMAL = ["branch_EVENT_only_x10", "branch_RECOVERY_only_x10", "branch_BOTH_x10"]
    for k in NONTHERMAL + THERMAL:
        if k not in a: problems.append(f"missing ablation case '{k}'")
    for k in NONTHERMAL:
        if a.get(k, {}).get("global_planning_feasible"):
            problems.append(f"'{k}' restored GLOBAL feasibility -> Case B: retract the "
                            f"thermal-dominant planning interpretation")
    for k in THERMAL:
        if not a.get(k, {}).get("global_planning_feasible"):
            problems.append(f"'{k}' did NOT restore global feasibility -> Case C: fixed-plan "
                            f"diagnostic does not match the global planning mechanism")
    assert not problems, "GLOBAL MECHANISM PROBLEMS:\n  " + "\n  ".join(problems)
    ce = a["branch_EVENT_only_x10"]["cost"]; cr = a["branch_RECOVERY_only_x10"]["cost"]
    print(f"GLOBAL MECHANISM PASS (Case A): with the first stage FREE, only branch-thermal "
          f"relaxations restore global planning feasibility; backlog, voltage, substation and "
          f"recovery charging power do not. Event-only and recovery-only relaxations differ in "
          f"optimal cost ({ce} vs {cr}), an asymmetry not yet interpreted pending trajectory diagnosis")

if __name__ == "__main__": test()
