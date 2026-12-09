"""
Independent-solver check of the exported planning MILPs.

The authors exported the pass-1 planning MILP of three cases to MPS
(``workflow/submission_v2/model/*.mps``, built by ``src/robust_planner_v3._build()``)
and recorded the CBC optimum, status and size in ``reference_optima.json``.
This script re-solves each MPS file with a different branch-and-cut code,
HiGHS (``highspy``), and checks

  * model size: number of columns and rows equal the recorded size;
  * status: Optimal;
  * objective: |z_HiGHS - z_CBC| <= 1e-6 * max(1, |z_CBC|).

Only the investment problem (pass 1) is exported; the recourse tie-break
(pass 2) does not change the objective. Agreement of two independent MILP
solvers on the optimum shows that the reported optimum is not an artifact of
one solver; it does not certify uniqueness of the first-stage solution (that
is the subject of the optimal-face analysis in the manuscript).

Exit status 0 only if all cases agree.
"""
from __future__ import annotations

import json
import sys
import time

from _common import load_json, make_parser, parse_root, workflow_dir

RTOL = 1e-6


def main() -> int:
    parser = make_parser("Re-solve the exported MILPs with HiGHS and compare with the recorded CBC optima.")
    parser.add_argument("--report", default=None,
                        help="JSON report (default: results/validation/cross_solver_report.json)")
    root, args = parse_root(parser)
    try:
        import highspy
    except ImportError:
        print("CROSS-SOLVER CHECK: SKIPPED — highspy is not installed (pip install highspy)")
        return 2
    model = workflow_dir(root) / "submission_v2" / "model"
    ref = load_json(model / "reference_optima.json")
    rows, ok_all = [], True
    for case, r in ref.items():
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("mip_rel_gap", 1e-9)
        h.setOptionValue("threads", 1)
        h.setOptionValue("random_seed", 0)
        t0 = time.perf_counter()
        h.readModel(str(model / f"{case}.mps"))
        h.run()
        dt = time.perf_counter() - t0
        lp = h.getLp()
        st = h.modelStatusToString(h.getModelStatus())
        z = h.getInfo().objective_function_value
        zr = r["objective_kUSD_per_yr"]
        checks = {"size": lp.num_col_ == r["n_variables"] and lp.num_row_ == r["n_constraints"],
                  "status": st == "Optimal" and r["status"] == "Optimal",
                  "objective": abs(z - zr) <= RTOL * max(1.0, abs(zr))}
        ok = all(checks.values())
        ok_all &= ok
        rows.append({"case": case, "highs_status": st, "highs_objective": z, "cbc_objective": zr,
                     "abs_difference": abs(z - zr), "columns": lp.num_col_, "rows": lp.num_row_,
                     "checks": checks, "passed": ok, "seconds": round(dt, 2)})
        print(f"  {'OK  ' if ok else 'FAIL'} {case}: HiGHS {st} {z:.9f} vs CBC {zr:.9f} "
              f"(|diff| {abs(z - zr):.1e}); {lp.num_col_} cols x {lp.num_row_} rows; {dt:.1f} s")
    status = "PASS" if ok_all else "FAIL"
    print(f"CROSS-SOLVER CHECK: {status} — {sum(r['passed'] for r in rows)}/{len(rows)} exported MILPs agree "
          f"(HiGHS {highspy.Highs().version() if hasattr(highspy.Highs(), 'version') else ''})".rstrip())
    rep = root / (args.report or "results/validation/cross_solver_report.json")
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text(json.dumps({"status": status, "rtol": RTOL, "cases": rows}, indent=2) + "\n", encoding="utf-8")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
