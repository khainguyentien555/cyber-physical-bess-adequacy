"""
run_rating_law.py <feeder> <m1,m2,...>
Tests whether the minimum recovery horizon obeys a thermal headroom law
    T*(m) = C / (m - m0)
when every synthetic branch rating is scaled by m. For each m:
  (1) the GLOBAL boundary on the model's 5 min grid (first stage free, bisection);
  (2) the continuous crossing from the fixed-plan certificate, which is affine in T_rec:
      lambda*(T) evaluated at two grid points on the boundary plan, T* = (1-a)/k.
Writes results/current/rating_law_<feeder>.json (appends new multipliers).
"""
import json, os, sys, copy, time, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp
from recovery_certificate import worst_lambda

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def scaled(scen, m, only=None):
    sc = copy.deepcopy(scen)
    sc["branch_limits_MVA"] = {k: v*(m if (only is None or k in only) else 1.0)
                               for k, v in scen["branch_limits_MVA"].items()}
    return sc


def feasible(f, sc, tm, s_ready=0.9):
    prev = EVENT["n_recovery"]; EVENT["n_recovery"] = tm // 5
    try:
        r = rp.solve_v3(f, sc, 1.0, 2, latency=2, arch="A", lex=False, soc_ready=s_ready)
        return r["feasible"], (r["plan_exact"] if r["feasible"] else None)
    finally:
        EVENT["n_recovery"] = prev


def global_boundary(f, sc, lo=5, hi=360):
    ok_hi, _ = feasible(f, sc, hi)
    if not ok_hi: return None, None, []
    tested = [(hi, True)]
    while hi - lo > 5:                       # invariant: lo infeasible or untested floor, hi feasible
        mid = 5 * round(((lo + hi) / 2) / 5)
        if mid in (lo, hi): mid = hi - 5
        ok, _ = feasible(f, sc, mid); tested.append((mid, ok))
        if ok: hi = mid
        else: lo = mid
    okb, plan = feasible(f, sc, hi)
    below, _ = feasible(f, sc, hi - 5) if hi - 5 >= 5 else (False, None)
    tested += [(hi - 5, below)]
    assert okb and not below, "boundary search inconsistent"
    return hi, plan, sorted(set(tested))


def continuous_crossing(f, sc, plan, tb, ceiling=1/0.9):
    """Two uncensored certificate points. A point at the readiness ceiling 1/s_ready is
    censored (lambda cannot exceed it) and is replaced by the next lower grid point."""
    pts, censored = [], []
    tm = tb
    while len(pts) < 2 and tm >= 5:
        w, ws, _ = worst_lambda(f, sc, plan, tm // 5, 0.9)
        if w >= ceiling - 1e-6: censored.append(tm)
        else: pts.append((tm, w))
        tm -= 5
    pts.sort()
    (t1, l1), (t2, l2) = pts
    k = (l2 - l1) / (t2 - t1); a = l1 - k * t1
    return {"lambda_points": pts, "censored_at_ceiling_min": censored, "slope_per_min": k, "intercept": a,
            "T_star_continuous_min": (1 - a) / k}


if __name__ == "__main__":
    fk = sys.argv[1]; ms = [float(x) for x in sys.argv[2].split(",")]
    GUESS = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "-" else None   # bracket centre, optional
    CONT = not (len(sys.argv) > 4 and sys.argv[4] == "nocont")                       # skip certificate crossing
    f33, f69 = load_feeders(os.path.join(ROOT, "data")); f = f33 if fk == "IEEE33" else f69
    scen = evcs_scenario(f)
    p = os.path.join(ROOT, "results", "current", f"rating_law_{fk}.json")
    out = json.load(open(p)) if os.path.exists(p) else {"feeder": fk, "rows": {}}
    for m in ms:
        t0 = time.time(); sc = scaled(scen, m)
        done = [r for r in out["rows"].values() if r.get("T_star_continuous_min")]
        tb = None
        if len(done) >= 2:                      # bracket only; the boundary itself is still verified
            import numpy as np
            M = np.array([r["multiplier"] for r in done]); T = np.array([r["T_star_continuous_min"] for r in done])
            A = np.vstack([T, -np.ones_like(T)]).T; m0, C = None, None
            # T*(m - m0) = C  ->  T*m = C + m0*T  (linear in C, m0)
            X = np.vstack([np.ones_like(T), T]).T; C, m0 = np.linalg.lstsq(X, T*M, rcond=None)[0]
            if m > m0 + 0.02:
                g = C / (m - m0); lo = max(5, 5*int(g//5) - 10); hi = 5*int(g//5) + 15
                try:
                    tb, plan, tested = global_boundary(f, sc, lo=lo, hi=hi)
                except AssertionError:
                    tb = None
        if tb is None and GUESS is not None:
            try:
                tb, plan, tested = global_boundary(f, sc, lo=max(5, GUESS - 20), hi=GUESS + 20)
            except AssertionError:
                tb = None
        if tb is None:
            tb, plan, tested = global_boundary(f, sc)
        row = {"multiplier": m, "global_boundary_min": tb, "grid_tests": tested}
        if tb is not None and CONT:
            row.update(continuous_crossing(f, sc, plan, tb))
        if tb is not None:
            row["E_boundary_MWh"] = round(sum(plan["Ebar"].values()), 5)
            row["P_boundary_MW"] = round(sum(plan["Pbar"].values()), 5)
        row["wall_s"] = round(time.time() - t0, 1)
        out["rows"][f"{m:.3f}"] = row
        print(f"  {fk} m={m:.3f}: grid boundary {tb} min, continuous "
              f"{row.get('T_star_continuous_min', float('nan')):.2f} min, intercept "
              f"{row.get('intercept', float('nan')):.1e}  ({row['wall_s']} s)", flush=True)
        gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
        out["_provenance"] = {"config_sha256": gen["_config_sha256"][:16],
                              "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                              "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
                              "generator_script": "src/run_rating_law.py",
                              "generator_sha256": sha(os.path.join(ROOT, "src", "run_rating_law.py")),
                              "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        json.dump(out, open(p, "w"), indent=2)
