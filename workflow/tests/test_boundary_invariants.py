"""Item 7: boundary internal-consistency invariants. Prevents another
coarse-sampling artifact: the declared boundary must equal min{T: feasible}, and
the 5-min grid point immediately below it must be tested AND infeasible."""
import sys, os, json

def _check(rows, key, name, problems):
    feas = sorted(r["Trec_min"] for r in rows if r.get(key))
    infeas = sorted(r["Trec_min"] for r in rows if not r.get(key))
    if not feas:
        problems.append(f"{name}: no feasible point in the series"); return None
    b = min(feas)
    below = b - 5
    if below not in infeas:
        problems.append(f"{name}: point {below} min immediately below boundary {b} "
                        f"is not tested-and-infeasible (coarse-sampling risk)")
    for t in infeas:
        if t > b:
            problems.append(f"{name}: non-monotone feasibility ({t} infeasible above boundary {b})")
    return b

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    cur = os.path.join(root, "results", "current")
    cert = json.load(open(os.path.join(cur, "recovery_certificate.json")))
    glob = json.load(open(os.path.join(cur, "global_recovery_sweep.json")))
    reg = json.load(open(os.path.join(cur, "registry_v4.json")))
    problems = []
    # orphan artifact must be gone
    if os.path.exists(os.path.join(cur, "boundary_refinement.json")):
        problems.append("orphan boundary_refinement.json still active")
    for fk in ("IEEE33", "IEEE69"):
        bc = _check(cert[fk]["sweep"], "certificate_feasible", f"{fk} fixed-plan", problems)
        bg = _check(glob[fk]["global_sweep"], "global_planning_feasible", f"{fk} global", problems)
        # declared values must equal the derived minima
        if bc is not None and cert[fk]["fixed_plan_boundary_min"] != bc:
            problems.append(f"{fk}: declared fixed-plan boundary "
                            f"{cert[fk]['fixed_plan_boundary_min']} != derived {bc}")
        if bg is not None and glob[fk]["global_boundary_min"] != bg:
            problems.append(f"{fk}: declared global boundary "
                            f"{glob[fk]['global_boundary_min']} != derived {bg}")
        # resizing flag must be derived, not asserted
        if bc is not None and bg is not None:
            if glob[fk]["resizing_shifts_boundary"] != (bg != bc):
                problems.append(f"{fk}: resizing_shifts_boundary inconsistent with the data")
        # registry must mirror the artifacts
        rb = reg["recovery_boundaries"][fk]
        if rb["fixed_plan_min_min"] != bc or rb["global_min_min"] != bg:
            problems.append(f"{fk}: registry recovery_boundaries disagree with artifacts")
    assert not problems, "BOUNDARY INVARIANT FAILURES:\n  " + "\n  ".join(problems)
    b33 = reg["recovery_boundaries"]["IEEE33"]; b69 = reg["recovery_boundaries"]["IEEE69"]
    print(f"BOUNDARY INVARIANTS PASS: IEEE33 global={b33['global_min_min']} "
          f"fixed={b33['fixed_plan_min_min']}, IEEE69 global={b69['global_min_min']} "
          f"fixed={b69['fixed_plan_min_min']}; each boundary = min(feasible) with the "
          f"5-min point below tested and infeasible")

if __name__ == "__main__": test()
