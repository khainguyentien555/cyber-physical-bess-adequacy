"""
run_gate4_recovery_sensitivity.py
One-at-a-time sensitivity around base case (33-bus, latency=10min i.e. step=2,
Gamma=2, rho=1.0, s_ready=0.2, soc0=0.9, eta=0.95, Tev=Trec=6 steps=30min).
Parameters: recovery-window duration, initial SoC, terminal readiness,
charge/discharge efficiency, event duration, background load, rho, Gamma.
Reports BESS MW/MWh, cost, feasibility, and whether central mechanism survives.
"""
import json, sys, os, copy
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

BASE_EVENT = dict(EVENT)

def solve(f, scen, **kw):
    defaults = dict(rho=1.0, Gamma=2, latency=2, arch="A", lex=False, soc_ready=0.2)
    defaults.update(kw)
    rho=defaults.pop("rho"); Gamma=defaults.pop("Gamma")
    r = rp.solve_v3(f, scen, rho, Gamma, **defaults)
    if r["feasible"]:
        return dict(feasible=True, P=round(sum(r["plan"]["Pbar"].values()),3),
                    E=round(sum(r["plan"]["Ebar"].values()),3), cost=r["cost"])
    return dict(feasible=False, status=r["status"])

def with_event(**over):
    e = dict(BASE_EVENT); e.update(over)
    for k in e: EVENT[k] = e[k]

if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, _ = load_feeders(d)
    scen = evcs_scenario(f33)
    out = {}

    print("=== 1. Recovery-window duration (n_recovery steps @5min) ===")
    row = {}
    for nrec_min in (15, 30, 60, 120):
        with_event(n_recovery=nrec_min//5)
        r = solve(f33, scen)
        row[f"{nrec_min}min"] = r
        print(f"  Trec={nrec_min}min: {r}")
    with_event(**BASE_EVENT); out["recovery_window"] = row

    print("=== 2. Initial SoC ===")
    row = {}
    for soc0 in (0.5, 0.7, 0.9):
        with_event(soc0=soc0)
        r = solve(f33, scen)
        row[str(soc0)] = r
        print(f"  soc0={soc0}: {r}")
    with_event(**BASE_EVENT); out["initial_soc"] = row

    print("=== 3. Terminal readiness ===")
    row = {}
    for sr in (0.2, 0.5, 0.8, 0.9):
        r = solve(f33, scen, soc_ready=sr)
        row[str(sr)] = r
        print(f"  s_ready={sr}: {r}")
    out["terminal_readiness"] = row

    print("=== 4. Charge/discharge efficiency (symmetric) ===")
    row = {}
    for eta in (0.90, 0.95, 0.98):
        with_event(eta_ch=eta, eta_dis=eta)
        r = solve(f33, scen)
        row[str(eta)] = r
        print(f"  eta={eta}: {r}")
    with_event(**BASE_EVENT); out["efficiency"] = row

    print("=== 5. Event duration (n_periods steps @5min) ===")
    row = {}
    for tev_min in (15, 30, 60):
        with_event(n_periods=tev_min//5)
        r = solve(f33, scen)
        row[f"{tev_min}min"] = r
        print(f"  Tev={tev_min}min: {r}")
    with_event(**BASE_EVENT); out["event_duration"] = row

    print("=== 6. Background load multiplier ===")
    row = {}
    for mult in (0.9, 1.0, 1.1, 1.2):
        f2 = copy.deepcopy(f33); f2.Pd = f2.Pd*mult; f2.Qd = f2.Qd*mult
        r = solve(f2, scen)
        row[str(mult)] = r
        print(f"  load_x{mult}: {r}")
    out["background_load"] = row

    print("=== 7. Disturbance intensity rho ===")
    row = {}
    for rho in (0.6, 0.8, 1.0):
        r = solve(f33, scen, rho=rho, Gamma=2)
        row[str(rho)] = r
        print(f"  rho={rho}: {r}")
    out["disturbance_intensity"] = row

    print("=== 8. Disturbance budget Gamma ===")
    row = {}
    for G in (1, 2, 3):
        r = solve(f33, scen, rho=1.0, Gamma=G)
        row[str(G)] = r
        print(f"  Gamma={G}: {r}")
    out["disturbance_budget"] = row

    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/recovery_sensitivity.json", "w"), indent=2)
    print("\nwrote ../results/current/recovery_sensitivity.json")
