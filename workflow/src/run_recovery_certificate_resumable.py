"""
run_recovery_certificate_resumable.py
Checkpointed production generator of results/current/recovery_certificate.json:
fixed-reference-plan joint certificate sweeps on both feeders and the eight
phase-isolated ablation rows on IEEE33, all through the shared implementation
src/recovery_certificate.py. Run repeatedly until COMPLETE.
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario
from recovery_certificate import worst_lambda, all_subsets
import run_recovery_certificate as G
from resumable import Resumable, ROOT, sha

F = dict(zip(("IEEE33", "IEEE69"), load_feeders(os.path.join(ROOT, "data"))))
SC = {k: evcs_scenario(v) for k, v in F.items()}
DESIGN = {"IEEE33": 12, "IEEE69": 24}                 # reference plan design horizon (5-min steps)
GRID = {"IEEE33": [30, 40, 45, 50, 55, 60], "IEEE69": [60, 65, 70, 75, 80]}
ABL = [("baseline", None, {}), ("zero_backlog", None, {"no_backlog": True}),
       ("voltage_relax_0.10pu", None, {"voltage_relax": 0.10}), ("substation_x10", {"substation": 10.0}, {}),
       ("recovery_pch_x10", None, {"pch_recovery_multiplier": 10.0}),
       ("branch_EVENT_only_x10", None, {"branch_event_multiplier": 10.0}),
       ("branch_RECOVERY_only_x10", None, {"branch_recovery_multiplier": 10.0}),
       ("branch_BOTH_x10", None, {"branch_event_multiplier": 10.0, "branch_recovery_multiplier": 10.0})]


def plan_to_json(pe):
    return {k: {str(kk): vv for kk, vv in v.items()} for k, v in pe.items()}


def plan_from_json(d):
    return {"y": {int(k): v for k, v in d["y"].items()}, "Pbar": {int(k): v for k, v in d["Pbar"].items()},
            "Ebar": {int(k): v for k, v in d["Ebar"].items()}, "Cc": dict(d["Cc"])}


if __name__ == "__main__":
    R = Resumable("recovery_certificate", "src/run_recovery_certificate_resumable.py",
                  extra_deps=["src/run_recovery_certificate.py", "src/resumable.py"])
    tasks = [(f"plan|{fk}", (lambda fk=fk: plan_to_json(G.reference_plan(F[fk], SC[fk], DESIGN[fk], 0.9))))
             for fk in F]
    R.run(tasks[:2])                                  # plans first; later tasks need them
    if all(k in R.state["done"] for k, _ in tasks):
        pe = {fk: plan_from_json(R.get(f"plan|{fk}")) for fk in F}
        for fk in F:
            tasks += [(f"pt|{fk}|{t}", (lambda fk=fk, t=t: G.sweep(F[fk], SC[fk], pe[fk], [t], 0.9)[0]))
                      for t in GRID[fk]]
        def abl_row(rx, kw):
            w, ws, _ = worst_lambda(F["IEEE33"], SC["IEEE33"], pe["IEEE33"], 6, 0.9, relax=rx, **kw)
            return {"worst_lambda": None if w is None else round(w, 6),
                    "crosses_one": bool(w is not None and w >= 1 - 1e-6), "worst_scenario": str(ws)}
        tasks += [(f"abl|{nm}", (lambda rx=rx, kw=kw: abl_row(rx, kw))) for nm, rx, kw in ABL]
        if R.run(tasks):
            out = {}
            for fk in F:
                rows = [R.get(f"pt|{fk}|{t}") for t in GRID[fk]]
                out[fk] = {"reference_plan_hash": G.plan_hash(pe[fk]), "reference_plan": R.get(f"plan|{fk}"),
                           "reference_plan_design_Trec_min": DESIGN[fk] * 5, "s_ready": 0.9, "latency_min": 10,
                           "Gamma": 2, "n_scenarios": len(all_subsets(SC[fk], 2)), "grid_resolution_min": 5,
                           "sweep": rows, "fixed_plan_boundary_min": G.derive_boundary(rows)}
            out["IEEE33"]["ablation"] = {nm: R.get(f"abl|{nm}") for nm, _, _ in ABL}
            out["IEEE33"]["ablation_note"] = ("Phase-isolated, fixed reference portfolio. Both event-only and "
                                              "recovery-only branch relaxation cross lambda = 1.")
            out["_implementation"] = {"certificate_module": "src/recovery_certificate.py",
                                      "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
                                      "semantics": "joint fixed-plan event+recovery lambda certificate"}
            out["_scope"] = ("lambda* >= 1 <=> the fixed-plan, fixed-scenario joint event+recovery recourse is "
                             "feasible. Not global investment feasibility (see global_recovery_sweep.json), not "
                             "plan optimality, not a universal threshold. Boundaries are min{T : feasible}.")
            R.finalize(out, len(tasks))
