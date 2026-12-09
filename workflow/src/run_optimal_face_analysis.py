"""
run_optimal_face_analysis.py
Optimal-face robustness of the thermal-mechanism claims.

Both relaxed cases attain lambda* = 1/s_ready (the ceiling from e_T <= Ebar), so
the optimal face is degenerate and a single optimal trajectory does NOT identify
the mechanism. lambda is pinned by EQUALITY to the solver-returned lambda*. This generator therefore computes, for each case, the
FULL min/max range of the three aggregate metrics over the lambda-optimal face,
using the SAME joint certificate model via recovery_certificate.face_range().
lambda is pinned with the EXACT solver value and a documented tolerance.
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
from recovery_certificate import lambda_for_scenario, face_range, EPS_LAMBDA
import run_recovery_certificate as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
CASES = [("normal", {}), ("event_x10", {"branch_event_multiplier": 10.0}),
         ("recovery_x10", {"branch_recovery_multiplier": 10.0})]
METRICS = ("Dev", "SoC", "Erec")


def analyse(feeder, scen, plan_exact, subset, Trec_steps=6, s_ready=0.9):
    out = {}
    for nm, kw in CASES:
        lam, st = lambda_for_scenario(feeder, scen, plan_exact, subset, Trec_steps,
                                      s_ready, **kw)
        row = {"lambda_star_exact": repr(lam), "lambda_star": round(lam, 6),
               "face_semantics": "solver-pinned optimal face (lambda == solver-returned lambda*)",
               "eps_lambda": None, "status": st}
        for m in METRICS:
            lo, s1 = face_range(feeder, scen, plan_exact, subset, Trec_steps, s_ready,
                                m, "min", lam, exact_face=True, **kw)
            hi, s2 = face_range(feeder, scen, plan_exact, subset, Trec_steps, s_ready,
                                m, "max", lam, exact_face=True, **kw)
            assert s1 == "Optimal" and s2 == "Optimal", f"{nm}/{m}: exact face infeasible"
            # EXACT extrema for all regression logic; display copies for tables only.
            row[m + "_exact"] = [repr(lo), repr(hi)]
            row[m + "_display"] = [None if lo is None else round(lo, 5),
                                   None if hi is None else round(hi, 5)]
            row[m] = row[m + "_display"]
        out[nm] = row
        print(f"  {nm:13s} lam*={row['lambda_star']:.6f} "
              f"Dev={row['Dev']} SoC={row['SoC']} Erec={row['Erec']}")
    return out


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, _ = load_feeders(d); s33 = evcs_scenario(f33)
    pe = G.reference_plan(f33, s33, 12, 0.9)
    print("=== IEEE33 optimal-face analysis (fixed plan, scenario ('C4',), Trec=30) ===")
    ranges = analyse(f33, s33, pe, ("C4",))
    n, e, r = ranges["normal"], ranges["event_x10"], ranges["recovery_x10"]
    EPS_NUM = 1e-6   # documented numerical tolerance for comparing exact extrema
    def ex(row, m): return [float(v) for v in row[m + "_exact"]]
    clauseB_equal = all(abs(ex(n, m)[i] - ex(r, m)[i]) <= EPS_NUM
                        for m in ("Dev", "SoC") for i in (0, 1))
    clauseB_shift = ex(r, "Erec")[0] > ex(n, "Erec")[0] + EPS_NUM and \
                    ex(r, "Erec")[1] > ex(n, "Erec")[1] + EPS_NUM
    clauseA_max = ex(e, "Dev")[1] < ex(n, "Dev")[1] - EPS_NUM
    clauseA_min = ex(e, "SoC")[0] > ex(n, "SoC")[0] + EPS_NUM
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    out = {
        "method": ("lambda is fixed by EQUALITY to the full solver-returned lambda*; no "
                   "epsilon-face relaxation is used in the active analysis. Six auxiliary LPs "
                   "then give min/max of aggregate event discharge (Dev), event-terminal SoC, "
                   "and recovery charge (Erec) over the solver-pinned optimal face, using the "
                   "SAME joint certificate model via recovery_certificate.face_range(). "
                   "lambda* is a finite-precision solver optimum, so this is described as a "
                   "solver-pinned optimal face, not a claim of exact arithmetic."),
        "reference_plan_hash": G.plan_hash(pe), "scenario": "('C4',)",
        "Trec_min": 30, "s_ready": 0.9, "ranges": ranges,
        "_ceiling_note": ("Relaxed cases attain lambda* = 1/s_ready, the ceiling imposed by "
                          "e_T <= Ebar; the face is degenerate so single-trajectory readings "
                          "are NOT identified."),
        "eps_num": EPS_NUM,
        "_clause_A_decision": {"max_Dev_decreases": bool(clauseA_max),
                               "min_SoC_increases": bool(clauseA_min),
                               "supported": bool(clauseA_max and clauseA_min)},
        "_clause_B_decision": {"event_ranges_equal_within_eps_num": bool(clauseB_equal),
                               "recovery_range_shifts_up": bool(clauseB_shift),
                               "supported": bool(clauseB_equal and clauseB_shift),
                               "max_abs_diff": max(abs(ex(n, m)[i] - ex(r, m)[i])
                                                   for m in ("Dev", "SoC") for i in (0, 1)),
                               "wording": ("numerically unchanged within solver tolerance "
                                           "(NOT bitwise identical)" if clauseB_equal
                                           else "NOT equal within solver tolerance")},
        "_clause_A_event": {
            "supported_statement": ("Event-stage thermal relaxation tightens the attainable bounds "
                                    "on aggregate event support: the maximum event discharge "
                                    "decreases and the minimum event-terminal SoC increases."),
            "evidence": f"max Dev {n['Dev'][1]} -> {e['Dev'][1]}; min SoC {n['SoC'][0]} -> {e['SoC'][0]}",
            "caveat": "intervals overlap; no unique event-discharge reduction and no percentage magnitude"},
        "_clause_B_recovery": {
            "supported_statement": ("Recovery-stage thermal relaxation leaves the attainable ranges "
                                    "of aggregate event discharge and event-terminal SoC NUMERICALLY "
                                    "UNCHANGED WITHIN SOLVER TOLERANCE while shifting the attainable "
                                    "recovery-charge range upward."),
            "evidence": f"Dev {n['Dev']} == {r['Dev']}; SoC {n['SoC']} == {r['SoC']}; Erec {n['Erec']} -> {r['Erec']}",
            "caveat": ("range equality of two aggregates does NOT establish equality of the full "
                       "event trajectory; 'without affecting the event trajectory' is NOT claimed")},
        "_RETRACTED": ("Point estimates from a single lambda-optimal vertex are NOT identified on "
                       "this degenerate face and are withdrawn as mechanism magnitudes."),
        "_provenance": {"config_sha256": gen["_config_sha256"][:16],
                        "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                        "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
                        "generator_script": "src/run_optimal_face_analysis.py",
                        "generator_sha256": sha(os.path.join(ROOT, "src", "run_optimal_face_analysis.py")),
                        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}}
    json.dump(out, open(os.path.join(ROOT, "results", "current", "optimal_face_analysis.json"), "w"), indent=2)
    print("wrote optimal_face_analysis.json")
