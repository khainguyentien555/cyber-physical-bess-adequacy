"""Four-way validation chain at the IEEE33 grid-resolved boundary:
global planner feasible AND min_w lambda* >= 1 AND independent replay PASS,
with nonlinear AC cross-referenced. The verifier must not call _build()."""
import os, json

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    p = os.path.join(root, "results", "current", "independent_replay.json")
    assert os.path.exists(p), "run src/run_independent_replay.py first"
    d = json.load(open(p))
    problems = []
    if not d.get("planner_feasible"): problems.append("planner not feasible at the boundary")
    if not d.get("certificate_pass"): problems.append(f"certificate lambda*={d.get('worst_lambda')} < 1")
    s = d["replay"]["_summary"]
    if not s["PASS"]: problems.append(f"replay failed: {s['failing_families']}")
    if s["max_equality_residual"] > s["tol_eq"]:
        problems.append(f"equality residual {s['max_equality_residual']} > {s['tol_eq']}")
    if not d.get("four_way_pass"): problems.append("four-way chain did not pass")
    # fourth leg must be the SAME-trajectory AC, not the broad battery
    ac = d.get("same_trajectory_ac")
    if ac is None:
        problems.append("same-trajectory AC missing — four-way claim is unsupported")
    else:
        if not ac["PASS"]: problems.append(f"same-trajectory AC failed: {ac['violation_sample']}")
        if ac["nonconverged"]: problems.append("same-trajectory AC had nonconverged steps")
        if "exact certificate trajectory" not in ac["trajectory"]:
            problems.append("AC used a rounded publication trajectory")
    if "nonlinear_ac_cross_reference" in d:
        problems.append("broad battery still labelled as the same-boundary cross-reference")
    # network replay must be NON-VACUOUS (real residuals, not absent comparison)
    for fam in ("branch_flow_balance", "voltage_recursion"):
        if d["replay"][fam]["max_abs_equality_residual"] == 0.0:
            problems.append(f"{fam}: zero residual suggests a vacuous check (no solver state)")
    # terminal backlog measured against the MODEL BOUND, not a tolerance
    tb = d["replay"]["terminal_backlog"]
    if "model_upper_bound" not in tb:
        problems.append("terminal backlog not measured against the model's own bound")
    # every required constraint family must actually be checked
    REQUIRED = ["soc_recursion", "soc_capacity", "converter_limits",
                "event_recovery_exclusivity", "ev_service_balance", "backlog_recursion",
                "terminal_backlog", "branch_flow_balance", "voltage_recursion",
                "branch_thermal_octagon", "substation_octagon", "voltage_bounds",
                "original_terminal_readiness", "certificate_terminal_margin",
                "cyber_service_semantics", "non_negativity"]
    for fam in REQUIRED:
        if fam not in d["replay"]: problems.append(f"constraint family '{fam}' not verified")
    # independence: the verifier must not import or call the planner's model builder
    import ast
    vpath = os.path.join(root, "src", "independent_replay.py")
    tree = ast.parse(open(vpath).read())          # inspect CODE, not docstrings
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = ([a.name for a in node.names] if isinstance(node, ast.Import)
                    else [node.module or ""])
            for m in mods:
                if "robust_planner" in m or "recovery_certificate" in m:
                    problems.append(f"verifier imports the planner/certificate module: {m}")
        if isinstance(node, ast.Attribute) and node.attr == "_build":
            problems.append("verifier calls _build() — not independent")
        if isinstance(node, ast.Name) and node.id == "_build":
            problems.append("verifier references _build() — not independent")
    assert not problems, "REPLAY PROBLEMS:\n  " + "\n  ".join(problems)
    print(f"INDEPENDENT REPLAY PASS: four-way chain holds at IEEE33 Trec="
          f"{d['Trec_min']}min s_ready={d['s_ready']} (lambda*={d['worst_lambda']}); "
          f"{len(REQUIRED)} constraint families re-derived without _build(); "
          f"max equality residual {s['max_equality_residual']:.2e} <= {s['tol_eq']}; "
          f"same-trajectory AC {ac['timesteps_checked']} steps / {ac['hard_violations']} "
          f"violations (Vmin {ac['worst_Vmin']})")

if __name__ == "__main__": test()
