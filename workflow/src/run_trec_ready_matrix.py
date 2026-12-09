"""
run_trec_ready_matrix.py
Regenerates the Trec x s_ready interaction matrix (4 x 4 = 16 cells).

Uses the FINAL LEXICOGRAPHIC recourse (lex=True) so the reported final SoC,
recharge energy and recharge power are CANONICAL (tie-broken by the physical
pass-2 objective) rather than an arbitrary feasible recourse. The pass-1
investment optimum is preserved and verified against the lex=False solve.

Trec in {15,30,60,120} min; s_ready in {0.2,0.5,0.8,0.9}.
Base: IEEE33, latency=10min, Gamma=2, rho=1.0.
"""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

TRECS = (15, 30, 60, 120)
READY = (0.2, 0.5, 0.8, 0.9)


def cell(f, scen, trec_min, sr):
    EVENT["n_recovery"] = trec_min // 5
    # pass-1 investment optimum (no tie-break) for invariance check
    r1 = rp.solve_v3(f, scen, 1.0, 2, latency=2, arch="A", lex=False, soc_ready=sr)
    if not r1["feasible"]:
        return {"feasible": False, "status": r1["status"]}
    # canonical lexicographic recourse
    r = rp.solve_v3(f, scen, 1.0, 2, latency=2, arch="A", lex=True,
                    soc_ready=sr, return_traj=True)
    assert r["feasible"]
    assert abs(r["cost"] - r1["cost"]) < 1e-3, \
        f"lex pass-2 changed investment cost at Trec={trec_min}, s_ready={sr}"
    p = r["plan_display"]; dt_h = EVENT["dt_min"]/60.0; T = r["T"]
    Ebar = sum(r["plan_exact"]["Ebar"].values())
    maxch = 0.0; chE = 0.0; minfinal = None; min_site_frac = None
    Eb = r["plan_exact"]["Ebar"]
    for atk, tr in r["traj"].items():
        if tr["pch"]: maxch = max(maxch, max(tr["pch"].values()))
        chE = max(chE, sum(tr["pch"].values())*dt_h)
        e_end = sum(v for k, v in tr["e"].items() if k.endswith(f"_{T}"))
        minfinal = e_end if minfinal is None else min(minfinal, e_end)
        # per-site terminal SoC fraction (minimum across sites and scenarios)
        for b, cap in Eb.items():
            if cap > 1e-9:
                ev = tr["e"].get(f"{b}_{T}")
                if ev is not None:
                    fr = ev/cap
                    min_site_frac = fr if min_site_frac is None else min(min_site_frac, fr)
    return {"feasible": True,
            "P": round(sum(r["plan_exact"]["Pbar"].values()), 4),
            "E": round(Ebar, 4),
            "C": round(sum(r["plan_exact"]["Cc"].values()), 4),
            "max_recharge_power_MW": round(maxch, 5),
            "recharge_energy_MWh": round(chE, 5),
            "final_soc_MWh": round(minfinal, 5),
            "final_soc_fraction_aggregate": round(minfinal/Ebar, 4) if Ebar > 1e-9 else None,
            "final_soc_fraction_min_per_site": round(min_site_frac, 4) if min_site_frac is not None else None,
            "cost": r["cost"], "recourse": "canonical lexicographic (pass-2)"}


def main(datadir="../data"):
    f33, _ = load_feeders(datadir)
    scen = evcs_scenario(f33)
    BASE = dict(EVENT)
    out = {"_config": {"feeder": "IEEE33", "latency_min": 10, "Gamma": 2, "rho": 1.0,
                       "recourse": "lexicographic pass-2 (canonical)"}}
    try:
        print("Trec | ready | feas |   P    |   E    |   C    | maxRechP | RechE  | SoC_frac | cost")
        for trec in TRECS:
            for sr in READY:
                c = cell(f33, scen, trec, sr)
                out[f"Trec{trec}_ready{sr}"] = c
                if c["feasible"]:
                    print(f"{trec:>4} |  {sr}  | YES  | {c['P']:.4f} | {c['E']:.4f} | "
                          f"{c['C']:.4f} | {c['max_recharge_power_MW']:.5f}  | "
                          f"{c['recharge_energy_MWh']:.4f} |  {c['final_soc_fraction_aggregate']}  | {c['cost']}")
                else:
                    print(f"{trec:>4} |  {sr}  |  NO  |   -    |   -    |   -    |    -     |   -    |    -     |  -")
    finally:
        for k in BASE: EVENT[k] = BASE[k]
    os.makedirs("../results/current", exist_ok=True)
    json.dump(out, open("../results/current/trec_ready_matrix.json", "w"), indent=2)
    print("wrote ../results/current/trec_ready_matrix.json")
    return out


if __name__ == "__main__":
    raise SystemExit("superseded: run src/run_surfaces_resumable.py trec_ready_matrix (checkpointed); this module is kept as a library")
    main(sys.argv[1] if len(sys.argv) > 1 else "../data")
