"""Optimal-face robustness. Both relaxed cases hit lambda*=1/s_ready, so the
lambda-optimal face is degenerate and single-trajectory readings are invalid.
Mechanism clauses must be supported by RANGES over the optimal face."""
import os, json

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    p = os.path.join(root, "results", "current", "optimal_face_analysis.json")
    assert os.path.exists(p), "run the optimal-face analysis first"
    full = json.load(open(p))
    d = full["ranges"]
    n, e, r = d["normal"], d["event_x10"], d["recovery_x10"]
    EPS = full["eps_num"]
    def ex(row, m): return [float(v) for v in row[m + "_exact"]]
    problems = []
    # ceiling degeneracy must be acknowledged
    for k in ("event_x10", "recovery_x10"):
        if abs(d[k]["lambda_star"] - 1/0.9) > 1e-3:
            problems.append(f"{k}: lambda* {d[k]['lambda_star']} is not the 1/s_ready ceiling")
    # CLAUSE B (robust): recovery relaxation leaves event ranges IDENTICAL and lifts recharge
    # Clause B adjudicated on EXACT extrema, never display-rounded values
    for m in ("Dev", "SoC"):
        for i in (0, 1):
            if abs(ex(n, m)[i] - ex(r, m)[i]) > EPS:
                problems.append(f"Clause B FAILS: exact {m}[{i}] differs by "
                                f"{abs(ex(n,m)[i]-ex(r,m)[i]):.3e} > eps_num {EPS}")
    if not (ex(r, "Erec")[0] > ex(n, "Erec")[0] + EPS and ex(r, "Erec")[1] > ex(n, "Erec")[1] + EPS):
        problems.append("Clause B FAILS: exact recharge range did not shift upward")
    # must not overstate as bitwise identical
    if "NOT bitwise identical" not in full["_clause_B_decision"]["wording"]:
        problems.append("Clause B wording overstates equality (must not claim bitwise identical)")
    # CLAUSE A (bounds only): ceiling of burden falls, floor of SoC rises
    if not (ex(e, "Dev")[1] < ex(n, "Dev")[1] - EPS):
        problems.append("Clause A FAILS: exact burden ceiling did not decrease")
    if not (ex(e, "SoC")[0] > ex(n, "SoC")[0] + EPS):
        problems.append("Clause A FAILS: exact SoC floor did not increase")
    # face must be the EXACT optimal face, not an epsilon face
    for k in ("normal", "event_x10", "recovery_x10"):
        if "solver-pinned optimal face" not in d[k].get("face_semantics", ""):
            problems.append(f"{k}: face_semantics is not the solver-pinned equality face")
        if d[k].get("eps_lambda") is not None:
            problems.append(f"{k}: eps_lambda should be None on the exact face")
    # the artifact must come from a generator that EXISTS and must carry the retraction
    full = json.load(open(p))
    gs = full["_provenance"]["generator_script"]
    assert os.path.exists(os.path.join(root, gs)), f"declared generator {gs} does not exist"
    assert "_RETRACTED" in json.dumps(full), "retraction of single-vertex percentages missing"
    # lambda must be pinned by the EXACT value, not a rounded literal
    for k in ("normal", "event_x10", "recovery_x10"):
        assert "lambda_star_exact" in d[k], f"{k}: exact lambda* not persisted"
    # Clause B must NOT be overstated as full-trajectory equality
    assert "NOT establish equality of the full event trajectory" in json.dumps(full["_clause_B_recovery"]), \
        "Clause B caveat (range equality != trajectory equality) missing"
    # active artifact must not describe an epsilon face when pinned by equality
    blob = json.dumps(full)
    if "lambda >= lambda* - eps" in blob or "lambda* - eps" in blob:
        problems.append("stale epsilon-face description in an equality-pinned artifact")
    if "EXACT optimal face" in blob or "exact mathematical optimal face" in blob:
        problems.append("overclaims exact arithmetic; lambda* is a finite-precision solver value")
    assert not problems, "OPTIMAL-FACE PROBLEMS:\n  " + "\n  ".join(problems)
    print(f"OPTIMAL FACE PASS: lambda* at the 1/s_ready ceiling (degenerate face acknowledged); "
          f"Clause B (event ranges numerically unchanged {n['Dev']}=={r['Dev']}, recharge "
          f"{n['Erec']}->{r['Erec']}); Clause A via bounds only (burden ceiling "
          f"{n['Dev'][1]}->{e['Dev'][1]}, SoC floor {n['SoC'][0]}->{e['SoC'][0]}); "
          f"solver-pinned equality face, solver-precision extrema, Clause B max_abs_diff "
          f"{full['_clause_B_decision']['max_abs_diff']:.2e} <= eps_num {EPS}")

if __name__ == "__main__": test()
