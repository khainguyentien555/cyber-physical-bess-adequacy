"""Locks the resolution of the rating-dependence criticism.
(1) Rating law: on both feeders the global boundary is monotone decreasing and convex
    in the uniform rating multiplier; the certificate is proportional to T_rec at every
    multiplier (intercept < 1e-5 after removing ceiling-censored points); the continuous
    crossing lies inside the global 5-min grid cell.
(2) Critical-set criterion S(0.10): scaling only S reproduces whole-feeder scaling;
    scaling only the remainder (uniformly or randomly) leaves the nominal boundary unchanged."""
import os, json
CUR = os.path.join(os.path.dirname(__file__), "..", "results", "current")
J = lambda n: json.load(open(os.path.join(CUR, n)))

def test():
    problems = []
    whole = {}
    for fk in ("IEEE33", "IEEE69"):
        rows = sorted(J(f"rating_law_{fk}.json")["rows"].values(), key=lambda r: r["multiplier"])
        whole[fk] = {r["multiplier"]: r["global_boundary_min"] for r in rows}
        T = [r["T_star_continuous_min"] for r in rows]; M = [r["multiplier"] for r in rows]
        if any(b >= a for a, b in zip(T, T[1:])): problems.append(f"{fk}: T* not decreasing")
        slopes = [(T[i+1]-T[i])/(M[i+1]-M[i]) for i in range(len(T)-1)]
        if any(s2 < s1 - 1e-6 for s1, s2 in zip(slopes, slopes[1:])): problems.append(f"{fk}: T* not convex")
        for r in rows:
            if abs(r["intercept"]) > 1e-5: problems.append(f"{fk} m={r['multiplier']}: intercept {r['intercept']:.1e}")
            g = r["global_boundary_min"]
            if not (g - 5 < r["T_star_continuous_min"] <= g + 1e-6):
                problems.append(f"{fk} m={r['multiplier']}: crossing {r['T_star_continuous_min']:.2f} outside ({g-5},{g}]")
        S = J(f"slack_criterion_{fk}.json"); nom = S["nominal_boundary_min"]
        for t in S["tests"]:
            if t["set"] == "crit" and t["global_boundary_min"] != whole[fk].get(t["m"]):
                problems.append(f"{fk}: critical set x{t['m']} gives {t['global_boundary_min']}, whole feeder {whole[fk].get(t['m'])}")
            inside = abs(1 - t["m"]) <= t["delta"] + 1e-9
            if t["set"] == "rest" and inside and t["global_boundary_min"] != nom:
                problems.append(f"{fk}: remainder x{t['m']} (inside delta) moved boundary to {t['global_boundary_min']}")
            if t["set"] == "rest" and not inside and t["global_boundary_min"] == nom:
                problems.append(f"{fk}: remainder x{t['m']} (outside delta) should move the boundary, manuscript claims it does")
        need = {("crit", 0.9), ("crit", 1.1), ("rest", 0.9), ("rest", 1.1)}
        if need - {(t["set"], t["m"]) for t in S["tests"]}: problems.append(f"{fk}: missing criterion tests")
        rnd = S.get("random", [])
        if len(rnd) < 6 or not all(d["boundary_unchanged"] for d in rnd):
            problems.append(f"{fk}: random remainder draws missing or boundary moved")
    assert not problems, "RATING DEPENDENCE PROBLEMS:\n  " + "\n  ".join(problems)
    print("RATING DEPENDENCE PASS: monotone convex T*(m) with proportional certificate on both feeders; "
          "critical set reproduces whole-feeder scaling and the remainder is inert (uniform and random)")

if __name__ == "__main__": test()
