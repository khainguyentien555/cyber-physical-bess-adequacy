"""
build_registry.py
Builds results/current/registry_v4.json, the single truth set, from ACTIVE artifacts only.
No finding in the registry is typed by hand: every entry under "findings" is computed
from the artifacts loaded below. Retired artifacts live under archive/ and are not read.
"""
import json, os, sys, glob, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CUR = os.path.join(ROOT, "results", "current")
ACTIVE = {   # registry key -> artifact file
    "crossfeeder_latency_readiness_surface": "crossfeeder_surface.json",
    "cost_sensitivity_and_value_of_latency": "cost_surface_vol.json",
    "cost_model_sourced": "cost_model_sourced.json",
    "trec_ready_matrix": "trec_ready_matrix.json",
    "ac_certification_full": "ac_certification_full.json",
    "ac_single_site_audit": "ac_single_site_audit_v2.json",
    "recovery_certificate": "recovery_certificate.json",
    "global_recovery_sweep": "global_recovery_sweep.json",
    "boundary_cap_audit": "boundary_cap_audit.json",
    "global_mechanism_ablation": "global_mechanism_ablation.json",
    "optimal_face_analysis": "optimal_face_analysis.json",
    "independent_replay": "independent_replay.json",
    "eic_supplementary": "eic_supplementary.json",
    "lambda_curve_IEEE33": "lambda_curve_IEEE33.json",
    "lambda_curve_IEEE69": "lambda_curve_IEEE69.json",
    "rating_law_IEEE33": "rating_law_IEEE33.json",
    "rating_law_IEEE69": "rating_law_IEEE69.json",
    "slack_criterion_IEEE33": "slack_criterion_IEEE33.json",
    "slack_criterion_IEEE69": "slack_criterion_IEEE69.json",
    "scalability": "scalability.json",
}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def build():
    import pulp, numpy, scipy
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    missing = [f for f in ACTIVE.values() if not os.path.exists(os.path.join(CUR, f))]
    assert not missing, f"active artifacts missing: {missing}"
    unlisted = sorted(set(os.path.basename(p) for p in glob.glob(os.path.join(CUR, "*.json")))
                      - set(ACTIVE.values()) - {"registry_v4.json"})
    assert not unlisted, f"artifacts in results/current not declared in the registry: {unlisted}"
    reg = {"_meta": {"name": "registry_v4", "single_truth_set": True, "rebuilt_from_source_files": True,
                     "config_sha256": gen["_config_sha256"], "python_version": sys.version.split()[0],
                     "pulp_version": pulp.__version__, "numpy_version": numpy.__version__,
                     "scipy_version": scipy.__version__, "solver": "CBC via PuLP", "ac_branch_margin": __import__("robust_planner_v3").AC_MARGIN,
                     "planner": "src/robust_planner_v3.py",
                     "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                     "source_hashes": {os.path.relpath(p, ROOT): sha(p)
                                       for p in sorted(glob.glob(os.path.join(ROOT, "src", "*.py")))},
                     "hand_typed_findings": False}}
    for k, f in ACTIVE.items():
        reg[k] = json.load(open(os.path.join(CUR, f)))
    c, g = reg["recovery_certificate"], reg["global_recovery_sweep"]
    reg["recovery_boundaries"] = {
        "grid_resolution_min": 5, "derived_from": ["recovery_certificate.json", "global_recovery_sweep.json"],
        **{fk: {"global_min_min": g[fk]["global_boundary_min"], "fixed_plan_min_min": c[fk]["fixed_plan_boundary_min"]}
           for fk in ("IEEE33", "IEEE69")}}
    ss, ac, cm = reg["ac_single_site_audit"], reg["ac_certification_full"]["_summary"], reg["cost_model_sourced"]
    reg["findings"] = {   # computed, never typed
        "distributed_support": {
            "any_single_site_viable": {fk: ss[fk]["any_single_bus_viable"] for fk in ("IEEE33", "IEEE69")},
            "least_violating_margin": {fk: ss[fk]["least_violating_bus_margin"] for fk in ("IEEE33", "IEEE69")}},
        "broad_ac_assessment": {"points": ac["total_operating_points_checked"], "hard_violations": ac["total_hard_violations"]},
        "cost_coefficient_invariance": {"first_stage_identical": cm["first_stage_identical_planning_vs_sourced"],
                                        "tau_crit_planning": cm["provisional"]["tau_crit_min"],
                                        "tau_crit_sourced": cm["sourced_NREL_CRF"]["tau_crit_min"]},
        "recovery_boundaries_coincide": {fk: reg["recovery_boundaries"][fk]["global_min_min"]
                                         == reg["recovery_boundaries"][fk]["fixed_plan_min_min"] for fk in ("IEEE33", "IEEE69")},
    }
    out = os.path.join(CUR, "registry_v4.json")
    json.dump(reg, open(out, "w"), indent=2)
    print(f"rebuilt {out}: {len(ACTIVE)} active artifacts, findings computed")
    return reg


if __name__ == "__main__":
    build()
