"""Exports the pass-1 planning MILP exactly as built by robust_planner_v3._build()
to solver-neutral MPS and LP files, and records the PuLP/CBC optimum for checking
any other solver (Gurobi, CPLEX, HiGHS, MATLAB intlinprog via mpsread)."""
import os, sys, json, pulp
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

CASES = [("ieee33_base_tau10_ready02", "IEEE33", 2, 0.2, 6),
         ("ieee33_boundary_tau10_ready09_trec60", "IEEE33", 2, 0.9, 12),
         ("ieee69_boundary_tau10_ready09_trec75", "IEEE69", 2, 0.9, 15)]
f33, f69 = load_feeders(os.path.join(ROOT, "data")); ref = {}
for name, fk, lat, sr, trec in CASES:
    f = f33 if fk == "IEEE33" else f69; scen = evcs_scenario(f)
    prev = EVENT["n_recovery"]; EVENT["n_recovery"] = trec
    prob, Cplan, V, traj, att, T, legE, thru = rp._build(f, scen, 1.0, 2, lat, "A", sr, 0.0)
    prob += Cplan
    prob.writeMPS(os.path.join(os.path.dirname(__file__), f"{name}.mps"))
    prob.writeLP(os.path.join(os.path.dirname(__file__), f"{name}.lp"))
    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    ref[name] = {"feeder": fk, "latency_min": lat*5, "s_ready": sr, "Trec_min": trec*5,
                 "status": pulp.LpStatus[prob.status], "objective_kUSD_per_yr": pulp.value(prob.objective),
                 "n_variables": len(prob.variables()), "n_constraints": len(prob.constraints),
                 "n_integer": sum(1 for v in prob.variables() if v.cat == "Integer")}
    EVENT["n_recovery"] = prev
    print(name, ref[name])
json.dump(ref, open(os.path.join(os.path.dirname(__file__), "reference_optima.json"), "w"), indent=2)
