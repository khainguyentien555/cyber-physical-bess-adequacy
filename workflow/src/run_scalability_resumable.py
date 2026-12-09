"""
run_scalability_resumable.py
Model size and pass-1 solve time of the planning MILP (tau = 10 min, s_ready = 0.2,
T_rec = 30 min) for each feeder and cardinality budget. Wall-clock times are machine
dependent and are reported as indicative only. Run repeatedly until COMPLETE.
"""
import os, sys, time, platform
import pulp
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario
import robust_planner_v3 as rp
from resumable import Resumable, ROOT

F = dict(zip(("IEEE33", "IEEE69"), load_feeders(os.path.join(ROOT, "data"))))
SC = {k: evcs_scenario(v) for k, v in F.items()}
CASES = [(fk, G) for fk in ("IEEE33", "IEEE69") for G in (1, 2, 3)]


def measure(fk, G):
    prob, Cplan, V, traj, attacks, T, legE, thru = rp._build(F[fk], SC[fk], 1.0, G, 2, "A", 0.2, 0.0)
    prob += Cplan
    t0 = time.time(); prob.solve(pulp.PULP_CBC_CMD(msg=0)); dt = time.time() - t0
    v = prob.variables()
    return {"feeder": fk, "Gamma": G, "n_attacks": len(attacks),
            "continuous_vars": sum(1 for x in v if x.cat != "Integer"),
            "binary_vars": sum(1 for x in v if x.cat == "Integer"),
            "constrs": len(prob.constraints), "pass1_solve_s": round(dt, 1),
            "status": pulp.LpStatus[prob.status], "objective": pulp.value(prob.objective)}


if __name__ == "__main__":
    R = Resumable("scalability", "src/run_scalability_resumable.py", extra_deps=["src/resumable.py"])
    tasks = [(f"{fk}|G{G}", (lambda fk=fk, G=G: measure(fk, G))) for fk, G in CASES]
    if R.run(tasks):
        R.finalize({"rows": [R.get(k) for k, _ in tasks],
                    "machine": {"python": platform.python_version(), "processor": platform.processor() or platform.machine(),
                                "note": "single CPU container; times indicative only"}}, len(tasks))
