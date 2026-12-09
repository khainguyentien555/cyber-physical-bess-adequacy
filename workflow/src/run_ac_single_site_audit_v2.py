"""
run_ac_single_site_audit_v2.py

CORRECTED SEMANTICS. The v1 audit wrongly required ONE common injection P_B to
satisfy EVERY disturbance subset. The robust planner allows scenario-dependent
recourse, so the correct condition is:

    a single site b is VIABLE  <=>  for EVERY required disturbance subset s,
                                    there EXISTS some P_B(s) in [0,50] MW that
                                    satisfies all nonlinear AC constraints.

A single site is RULED OUT only if at least one required subset admits no
feasible injection at all.

Method per (bus, subset): coarse scan over [0,50] MW, then adaptive local
refinement (golden-section-style bracketing) around the coarse minimum of a
scalar violation margin, so infeasibility is not claimed from grid resolution
alone. We report, for the worst subset, the minimum violation margin and the
binding constraint.

Violation margin (0 => feasible): max over
    (Vmin_lim - Vmin)/Vmin_lim, (Vmax - Vmax_lim)/Vmax_lim,
    max_l (S_l - S_l^max)/S_l^max, (S_sub - S_sub^max)/S_sub^max
"""
import json, sys, os
import numpy as np
from itertools import combinations
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, LIMITS
from ac_powerflow import ac_pf

COARSE = np.concatenate([np.arange(0.0, 10.01, 0.5), np.arange(11.0, 51.0, 2.0)])


def violation_margin(f, scen, Pinj, Qinj):
    """0 or below => feasible. Returns (margin, binding_constraint)."""
    r = ac_pf(f, Pinj, Qinj, vslack=LIMITS["Vslack"])
    if not r["finite"] or not r["converged"]:
        return 1e6, "nonconverged"
    worst, which = -1e9, "none"
    m = (LIMITS["Vmin"] - r["Vmin"]) / LIMITS["Vmin"]
    if m > worst: worst, which = m, f"Vmin({r['Vmin']:.4f})"
    m = (r["Vmax"] - LIMITS["Vmax"]) / LIMITS["Vmax"]
    if m > worst: worst, which = m, f"Vmax({r['Vmax']:.4f})"
    Sbr = np.sqrt(r["br_P"]**2 + r["br_Q"]**2)
    blim = scen["branch_limits_MVA"]
    for k in range(f.nbr):
        if f.base_closed[k] and np.isfinite(Sbr[k]):
            lim = blim.get(k, 10.0)
            m = (Sbr[k] - lim) / lim
            if m > worst: worst, which = m, f"branch{k}"
    head = [k for k in range(f.nbr) if f.base_closed[k] and f.br_from[k] == f.slack]
    Ps = sum(r["br_P"][k] for k in head if np.isfinite(r["br_P"][k]))
    Qs = sum(r["br_Q"][k] for k in head if np.isfinite(r["br_Q"][k]))
    m = (np.hypot(Ps, Qs) - scen["Ssub_MVA"]) / scen["Ssub_MVA"]
    if m > worst: worst, which = m, "substation"
    return worst, which


def base_injections(f, scen, attacked, rho=1.0):
    Pinj = -f.Pd.copy(); Qinj = -f.Qd.copy()
    for j, cl in scen["clusters"].items():
        p = cl["P_ev0"] + (rho*(cl["P_cap"]-cl["P_ev0"]) if j in attacked else 0.0)
        Pinj[cl["bus"]] -= p; Qinj[cl["bus"]] -= p*cl["tan_phi"]
    return Pinj, Qinj


def best_injection(f, scen, b, subset, rho=1.0, tol=1e-4):
    """Minimise violation margin over P_B in [0,50] for ONE subset.
    Coarse scan + adaptive ternary refinement. Returns (min_margin, P*, binding)."""
    Pinj0, Qinj0 = base_injections(f, scen, subset, rho)

    def g(P):
        Pi = Pinj0.copy(); Pi[b] += P
        return violation_margin(f, scen, Pi, Qinj0)

    vals = [(g(P)[0], P) for P in COARSE]
    mval, mP = min(vals, key=lambda t: t[0])
    if mval <= 0:                      # already feasible on the coarse grid
        _, which = g(mP)
        return mval, float(mP), which
    # adaptive refinement around the coarse minimiser
    idx = int(np.argmin([v for v, _ in vals]))
    lo = COARSE[max(idx-1, 0)]; hi = COARSE[min(idx+1, len(COARSE)-1)]
    for _ in range(60):
        if hi - lo < tol: break
        m1 = lo + (hi-lo)/3.0; m2 = hi - (hi-lo)/3.0
        if g(m1)[0] <= g(m2)[0]: hi = m2
        else: lo = m1
        mid = 0.5*(lo+hi)
        v, _w = g(mid)
        if v < mval: mval, mP = v, mid
        if v <= 0: break
    mval2, which = g(mP)
    return min(mval, mval2), float(mP), which


def audit(f, scen, Gamma=2, rho=1.0):
    clusters = list(scen["clusters"].keys())
    subsets = list(combinations(clusters, min(Gamma, len(clusters))))
    buses = [b for b in range(f.n) if b != f.slack]
    per_bus = {}
    viable = []
    for b in buses:
        rec = {}
        all_ok = True
        worst_sub, worst_margin, worst_bind = None, -1e9, None
        for s in subsets:
            mrg, Pstar, bind = best_injection(f, scen, b, s, rho)
            rec["+".join(s)] = {"min_violation_margin": round(float(mrg), 6),
                                "best_injection_MW": round(Pstar, 4),
                                "binding": bind,
                                "feasible": bool(mrg <= 0)}
            if mrg > 0:
                all_ok = False
            if mrg > worst_margin:
                worst_margin, worst_sub, worst_bind = mrg, "+".join(s), bind
        per_bus[str(b)] = {"viable_single_site": all_ok, "subsets": rec,
                           "worst_subset": worst_sub,
                           "worst_min_violation_margin": round(float(worst_margin), 6),
                           "worst_binding_constraint": worst_bind}
        if all_ok: viable.append(b)
    # best (least-violating) bus for reporting
    best_bus = min(per_bus, key=lambda k: per_bus[k]["worst_min_violation_margin"])
    return {"semantics": "scenario-dependent recourse: a bus is viable iff EVERY subset admits SOME feasible injection",
            "n_buses_tested": len(buses), "n_subsets": len(subsets),
            "injection_range_MW": [0.0, 50.0],
            "method": "coarse scan (0.5/2.0 MW) + adaptive ternary refinement to 1e-4 MW",
            "viable_single_site_buses": viable,
            "any_single_bus_viable": len(viable) > 0,
            "least_violating_bus": best_bus,
            "least_violating_bus_margin": per_bus[best_bus]["worst_min_violation_margin"],
            "least_violating_bus_binding": per_bus[best_bus]["worst_binding_constraint"],
            "per_bus": per_bus}


if __name__ == "__main__":
    raise SystemExit("superseded: run src/run_ac_resumable.py ac_single_site_audit_v2 (checkpointed); this module is kept as a library")
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    out = {}
    for f in (f33, f69):
        scen = evcs_scenario(f)
        print(f"=== {f.name}: CORRECTED single-site audit (scenario-dependent recourse) ===")
        r = audit(f, scen)
        out[f.name] = r
        print(f"  any single bus viable? {r['any_single_bus_viable']}  "
              f"viable buses: {r['viable_single_site_buses']}")
        print(f"  least-violating bus {r['least_violating_bus']}: "
              f"margin={r['least_violating_bus_margin']} binding={r['least_violating_bus_binding']}")
    any_viable = any(out[k]["any_single_bus_viable"] for k in ("IEEE33", "IEEE69"))
    out["_verdict"] = ("SINGLE-SITE VIABLE under scenario-dependent recourse -> distributed "
                       "necessity must be WEAKENED to planning-model necessity"
                       if any_viable else
                       "no single site viable even with scenario-dependent recourse -> "
                       "nonlinear-AC-supported PHYSICAL necessity")
    print(f"\nVERDICT: {out['_verdict']}")
    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/ac_single_site_audit_v2.json", "w"), indent=2)
    print("wrote ../results/current/ac_single_site_audit_v2.json")
