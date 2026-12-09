"""
run_independent_replay.py
Four-way validation at the IEEE33 grid-resolved boundary:
  global planner feasible  AND  min_w lambda* >= 1  AND  independent replay PASS
  (nonlinear AC certification is cross-referenced from the AC battery artifact).
The replay verifier does NOT call robust_planner_v3._build() and rebuilds the
feeder topology and every physical relation independently.
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT, LIMITS
import robust_planner_v3 as rp
from recovery_certificate import lambda_for_scenario, worst_lambda
from independent_replay import replay

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def ac_same_trajectory(feeder, scen, plan_exact, ex):
    """Nonlinear AC certification of the SAME exact certificate trajectory
    (not the broad battery, not a rounded publication trajectory)."""
    import numpy as np
    from ac_powerflow import ac_pf
    T = ex["T"]; cand = list(plan_exact["Pbar"].keys())
    blim = scen["branch_limits_MVA"]; Ssub = scen["Ssub_MVA"]
    worstV, worstVmax, maxSover, maxSubover, nonconv, viol = 9.9, -9.9, 0.0, 0.0, 0, []
    for t in range(T):
        Pinj = -feeder.Pd.copy(); Qinj = -feeder.Qd.copy()
        for j, cl in scen["clusters"].items():
            s = ex["srv_leg"].get(f"{j}_{t}", 0.0) + ex["srv_cy"].get(f"{j}_{t}", 0.0)
            Pinj[cl["bus"]] -= s; Qinj[cl["bus"]] -= s*cl["tan_phi"]
        for b in cand:
            Pinj[b] += ex["pdis"].get(f"{b}_{t}", 0.0) - ex["pch"].get(f"{b}_{t}", 0.0)
        r = ac_pf(feeder, Pinj, Qinj, vslack=LIMITS["Vslack"])
        if not (r["finite"] and r["converged"]):
            nonconv += 1; viol.append((t, "nonconverged")); continue
        worstV = min(worstV, r["Vmin"]); worstVmax = max(worstVmax, r["Vmax"])
        if r["Vmin"] < LIMITS["Vmin"] - 1e-3: viol.append((t, f"Vmin={r['Vmin']:.4f}"))
        if r["Vmax"] > LIMITS["Vmax"] + 1e-3: viol.append((t, f"Vmax={r['Vmax']:.4f}"))
        Sbr = np.sqrt(r["br_P"]**2 + r["br_Q"]**2)
        for k in range(feeder.nbr):
            if feeder.base_closed[k] and np.isfinite(Sbr[k]):
                lim = blim.get(k, 10.0); over = (Sbr[k]-lim)/lim
                maxSover = max(maxSover, over)
                if over > 1e-3: viol.append((t, f"branch{k} over {over:.4f}"))
        head = [k for k in range(feeder.nbr)
                if feeder.base_closed[k] and feeder.br_from[k] == feeder.slack]
        Ps = sum(r["br_P"][k] for k in head if np.isfinite(r["br_P"][k]))
        Qs = sum(r["br_Q"][k] for k in head if np.isfinite(r["br_Q"][k]))
        so = (np.hypot(Ps, Qs)-Ssub)/Ssub; maxSubover = max(maxSubover, so)
        if so > 1e-3: viol.append((t, f"substation over {so:.4f}"))
    return {"timesteps_checked": T, "nonconverged": nonconv,
            "worst_Vmin": round(float(worstV), 6), "worst_Vmax": round(float(worstVmax), 6),
            "max_branch_overload_frac": round(float(maxSover), 8),
            "max_substation_overload_frac": round(float(maxSubover), 8),
            "hard_violations": len(viol), "violation_sample": viol[:5],
            "trajectory": "exact certificate trajectory (not the 5-decimal publication copy)",
            "PASS": bool(len(viol) == 0 and nonconv == 0)}


def four_way(feeder, scen, Trec_steps=12, s_ready=0.9, latency=2):
    prev = EVENT.get("n_recovery"); EVENT["n_recovery"] = Trec_steps
    try:
        r = rp.solve_v3(feeder, scen, 1.0, 2, latency=latency, arch="A",
                        lex=True, soc_ready=s_ready)
        assert r["feasible"], "planner infeasible at the boundary"
        pe = r["plan_exact"]
        w, ws, _ = worst_lambda(feeder, scen, pe, Trec_steps, s_ready)
        lam, st, ex = lambda_for_scenario(feeder, scen, pe, ws, Trec_steps, s_ready,
                                          return_exact_traj=True)
        ex["s_ready"] = s_ready
        R = replay(feeder, scen, pe, ex, EVENT, LIMITS, rp.AC_MARGIN, ex["Tev"], ex["T"])
        AC = ac_same_trajectory(feeder, scen, pe, ex)
        return {"feeder": feeder.name, "Trec_min": Trec_steps*EVENT["dt_min"],
                "s_ready": s_ready, "planner_feasible": True,
                "worst_lambda": round(w, 6), "certificate_pass": bool(w >= 1 - 1e-6),
                "worst_scenario": str(ws), "replay": R,
                "same_trajectory_ac": AC,
                "four_way_pass": bool(w >= 1 - 1e-6 and R["_summary"]["PASS"] and AC["PASS"])}
    finally:
        if prev is not None: EVENT["n_recovery"] = prev


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, _ = load_feeders(d)
    print("=== IEEE33 four-way validation at Trec=60 min, s_ready=0.9 ===")
    res = four_way(f33, evcs_scenario(f33))
    for k, v in res["replay"].items():
        if k != "_summary":
            print(f"  {k:28s} {v}")
    print("  summary:", res["replay"]["_summary"])
    print("  same-trajectory AC:", res["same_trajectory_ac"]["PASS"],
          res["same_trajectory_ac"])
    print("  FOUR-WAY PASS:", res["four_way_pass"])
    acp = os.path.join(ROOT, "results", "current", "ac_certification_full.json")
    if os.path.exists(acp):
        ac = json.load(open(acp))["_summary"]
        res["broad_ac_battery_separate_statement"] = {
            "operating_points_checked": ac["total_operating_points_checked"],
            "hard_violations": ac["total_hard_violations"],
            "note": ("SEPARATE broad robustness evidence. It does NOT contain the "
                     "Trec=60min / s_ready=0.9 boundary case and is NOT the fourth leg "
                     "of the same-boundary chain; the fourth leg is same_trajectory_ac.")}
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    res["_provenance"] = {"config_sha256": gen["_config_sha256"][:16],
                          "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                          "verifier_sha256": sha(os.path.join(ROOT, "src", "independent_replay.py")),
                          "generator_script": "src/run_independent_replay.py",
                          "generator_sha256": sha(os.path.join(ROOT, "src", "run_independent_replay.py")),
                          "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    json.dump(res, open(os.path.join(ROOT, "results", "current", "independent_replay.json"), "w"), indent=2)
    print("wrote independent_replay.json")
