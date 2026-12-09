"""
run_ac_single_site_audit.py
INDEPENDENT nonlinear-AC audit of the distributed-necessity claim.

For every non-slack bus b, and for the worst disturbance subsets during the
uncontrollable (latency) interval, sweep a very wide single-BESS real-power
injection range and test whether ANY injection satisfies the FULL nonlinear AC
limits: Vmin, Vmax, per-branch MVA, substation MVA.

This does NOT use the LinDistFlow planning model - it is an independent check
on the nonlinear AC solver only. If no bus admits any feasible injection, the
distributed-necessity claim is nonlinear-AC-supported physical necessity.
Otherwise it must be weakened to planning-model necessity.

Worst-case operating point tested: during the uncontrollable interval the
compromised clusters draw full manipulated demand (p_ev0 + rho*(P_cap-p_ev0)),
uncompromised clusters draw p_ev0, background load at nominal, and a single
BESS at bus b injects P_inj (reactive support not assumed).
"""
import json, sys, os
import numpy as np
from itertools import combinations
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, LIMITS
from ac_powerflow import ac_pf

P_GRID = np.concatenate([np.arange(0.0, 10.01, 0.25), np.arange(11.0, 51.0, 1.0)])


def ac_ok(f, scen, Pinj, Qinj):
    r = ac_pf(f, Pinj, Qinj, vslack=LIMITS["Vslack"])
    if not r["finite"] or not r["converged"]:
        return False, "nonconverged"
    if r["Vmin"] < LIMITS["Vmin"] - 1e-3: return False, f"Vmin={r['Vmin']:.4f}"
    if r["Vmax"] > LIMITS["Vmax"] + 1e-3: return False, f"Vmax={r['Vmax']:.4f}"
    Sbr = np.sqrt(r["br_P"]**2 + r["br_Q"]**2)
    blim = scen["branch_limits_MVA"]
    for k in range(f.nbr):
        if f.base_closed[k] and np.isfinite(Sbr[k]):
            lim = blim.get(k, 10.0)
            if (Sbr[k]-lim)/lim > 1e-3: return False, f"branch{k}"
    head = [k for k in range(f.nbr) if f.base_closed[k] and f.br_from[k] == f.slack]
    Ps = sum(r["br_P"][k] for k in head if np.isfinite(r["br_P"][k]))
    Qs = sum(r["br_Q"][k] for k in head if np.isfinite(r["br_Q"][k]))
    if (np.hypot(Ps, Qs)-scen["Ssub_MVA"])/scen["Ssub_MVA"] > 1e-3: return False, "substation"
    return True, "ok"


def base_injections(f, scen, attacked, rho=1.0):
    Pinj = -f.Pd.copy(); Qinj = -f.Qd.copy()
    for j, cl in scen["clusters"].items():
        p = cl["P_ev0"] + (rho*(cl["P_cap"]-cl["P_ev0"]) if j in attacked else 0.0)
        Pinj[cl["bus"]] -= p; Qinj[cl["bus"]] -= p*cl["tan_phi"]
    return Pinj, Qinj


def audit(f, scen, Gamma=2, rho=1.0):
    clusters = list(scen["clusters"].keys())
    subsets = list(combinations(clusters, min(Gamma, len(clusters))))
    buses = [b for b in range(f.n) if b != f.slack]
    per_bus = {}
    any_bus_feasible = False
    for b in buses:
        feas_all = []          # injections feasible for EVERY worst subset
        for P in P_GRID:
            ok_all = True
            for sub in subsets:
                Pinj, Qinj = base_injections(f, scen, sub, rho)
                Pi = Pinj.copy(); Pi[b] += P
                ok, _ = ac_ok(f, scen, Pi, Qinj)
                if not ok: ok_all = False; break
            if ok_all: feas_all.append(float(P))
        if feas_all:
            any_bus_feasible = True
            per_bus[str(b)] = {"feasible_injection_MW_min": min(feas_all),
                               "feasible_injection_MW_max": max(feas_all),
                               "n_feasible_grid_points": len(feas_all)}
    return {"n_buses_tested": len(buses), "n_subsets": len(subsets),
            "injection_grid_MW": [float(P_GRID.min()), float(P_GRID.max()), len(P_GRID)],
            "any_single_bus_AC_feasible": any_bus_feasible,
            "feasible_buses": per_bus}


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    out = {}
    for f in (f33, f69):
        scen = evcs_scenario(f)
        print(f"=== {f.name}: nonlinear-AC single-site audit "
              f"({f.n-1} buses x wide injection grid x worst subsets) ===")
        r = audit(f, scen)
        out[f.name] = r
        print(f"  any single bus AC-feasible? {r['any_single_bus_AC_feasible']}")
        if r["feasible_buses"]:
            for b, v in list(r["feasible_buses"].items())[:5]:
                print(f"    bus {b}: feasible injection {v['feasible_injection_MW_min']}"
                      f"-{v['feasible_injection_MW_max']} MW")
    verdict = ("planning-model necessity ONLY (nonlinear AC admits a single-site solution)"
               if any(out[k]["any_single_bus_AC_feasible"] for k in out)
               else "nonlinear-AC-supported PHYSICAL necessity (no single bus admits any feasible injection)")
    out["_verdict"] = verdict
    print(f"\nVERDICT: {verdict}")
    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/ac_single_site_audit.json", "w"), indent=2)
    print("wrote ../results/current/ac_single_site_audit.json")
