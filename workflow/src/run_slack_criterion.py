"""
run_slack_criterion.py <feeder> <stage> [args]
Screening criterion for which branch ratings govern the recovery horizon.
  stage "rank"   : exact certificate trajectory at the nominal boundary (worst scenario);
                   loading of every branch relative to its planning limit, event and recovery.
  stage "test S m": critical set S(delta) = site-feeding branches U {k : max loading >= 1 - delta};
                   scale S (label "crit") or its complement ("rest") by m and re-locate
                   the global boundary on the 5-min grid.
Prediction under test: scaling S reproduces all-branch scaling, scaling the rest leaves the
nominal boundary unchanged, for |1 - m| <= delta.
Writes results/current/slack_criterion_<feeder>.json.
"""
import json, os, sys, hashlib, datetime
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp
from recovery_certificate import worst_lambda, lambda_for_scenario
from run_rating_law import scaled, global_boundary

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]

fk, stage = sys.argv[1], sys.argv[2]
f33, f69 = load_feeders(os.path.join(ROOT, "data")); f = f33 if fk == "IEEE33" else f69
scen = evcs_scenario(f)
reg = json.load(open(os.path.join(ROOT, "results", "current", "registry_v4.json")))
g = reg["recovery_boundaries"][fk]["global_min_min"]
P = os.path.join(ROOT, "results", "current", f"slack_criterion_{fk}.json")
out = json.load(open(P)) if os.path.exists(P) else {"feeder": fk, "nominal_boundary_min": g, "tests": []}
site_bus = {c["bus"] for c in scen["clusters"].values()}
site_br = sorted(k for k in scen["branch_limits_MVA"] if int(f.br_to[k]) in site_bus)

if stage == "rank":
    prev = EVENT["n_recovery"]; EVENT["n_recovery"] = g // 5
    pe = rp.solve_v3(f, scen, 1.0, 2, latency=2, arch="A", lex=True, soc_ready=0.9)["plan_exact"]
    w, ws, _ = worst_lambda(f, scen, pe, g // 5, 0.9)
    lam, st, ex = lambda_for_scenario(f, scen, pe, ws, g // 5, 0.9, return_exact_traj=True)
    EVENT["n_recovery"] = prev
    T, Tev = ex["T"], ex["Tev"]; L = {}
    for k in scen["branch_limits_MVA"]:
        s = [np.hypot(ex["P_exact"].get(f"{k}_{t}", 0.0), ex["Q_exact"].get(f"{k}_{t}", 0.0))
             / (rp.AC_MARGIN * scen["branch_limits_MVA"][k]) for t in range(T)]
        L[str(k)] = {"to_bus": int(f.br_to[k]) + 1, "site_feeding": k in site_br,
                     "event_max": round(max(s[:Tev]), 5), "recovery_max": round(max(s[Tev:]), 5)}
    out.update({"worst_scenario": str(ws), "lambda": lam, "loading": L, "site_branches": site_br})
    top = sorted(L.items(), key=lambda kv: -max(kv[1]["event_max"], kv[1]["recovery_max"]))[:8]
    for k, v in top:
        print(f"  branch {k:>3} -> bus {v['to_bus']:>3}  site={v['site_feeding']!s:5}  "
              f"event {v['event_max']:.3f}  recovery {v['recovery_max']:.3f}")
elif stage == "test":
    which, m, delta = sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
    L = out["loading"]
    crit = set(site_br) | {int(k) for k, v in L.items() if max(v["event_max"], v["recovery_max"]) >= 1 - delta}
    only = crit if which == "crit" else set(scen["branch_limits_MVA"]) - crit
    guess = int(sys.argv[6]) if len(sys.argv) > 6 else g
    try:
        b, _, tested = global_boundary(f, scaled(scen, m, only=only), lo=max(5, guess - 20), hi=guess + 25)
    except AssertionError:
        b, _, tested = global_boundary(f, scaled(scen, m, only=only))
    out["tests"] = [t for t in out["tests"] if not (t["set"] == which and t["m"] == m and t["delta"] == delta)]
    out["tests"].append({"set": which, "m": m, "delta": delta, "critical_set": sorted(crit),
                         "critical_to_bus": sorted(int(f.br_to[k]) + 1 for k in crit),
                         "global_boundary_min": b, "grid_tests": tested})
    print(f"  {fk}: delta={delta} critical set -> buses {sorted(int(f.br_to[k]) + 1 for k in crit)}; "
          f"scale {which} x{m} -> boundary {b} min")
elif stage == "random":
    import random, copy
    from run_rating_law import feasible
    n, lo_m, hi_m, delta = int(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6])
    L = out["loading"]
    crit = set(site_br) | {int(k) for k, v in L.items() if max(v["event_max"], v["recovery_max"]) >= 1 - delta}
    rest = [k for k in scen["branch_limits_MVA"] if k not in crit]
    rnd = random.Random(20260923); out.setdefault("random", [])
    have = {r["draw"] for r in out["random"] if r["range"] == [lo_m, hi_m]}
    for i in range(n):
        mult = {k: rnd.uniform(lo_m, hi_m) for k in rest}
        if i in have: continue
        sc = copy.deepcopy(scen)
        for k, v in mult.items(): sc["branch_limits_MVA"][k] = scen["branch_limits_MVA"][k] * v
        ok, _ = feasible(f, sc, g); below, _ = feasible(f, sc, g - 5)
        out["random"].append({"range": [lo_m, hi_m], "draw": i, "delta": delta, "n_rest": len(rest),
                              "min_m": round(min(mult.values()), 4), "max_m": round(max(mult.values()), 4),
                              "boundary_unchanged": bool(ok and not below)})
        print(f"  {fk} draw {i}: rest multipliers [{min(mult.values()):.3f},{max(mult.values()):.3f}] "
              f"-> feasible@{g}={ok}, feasible@{g-5}={below}", flush=True)
        json.dump(out, open(P, "w"), indent=2)
gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
out["_provenance"] = {"config_sha256": gen["_config_sha256"][:16],
                      "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                      "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
                      "generator_script": "src/run_slack_criterion.py",
                      "generator_sha256": sha(os.path.join(ROOT, "src", "run_slack_criterion.py")),
                      "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
json.dump(out, open(P, "w"), indent=2)
