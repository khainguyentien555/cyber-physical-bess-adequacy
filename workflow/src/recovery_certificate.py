"""
recovery_certificate.py
SINGLE shared implementation of the joint event+recovery deliverability
certificate. Used by BOTH the production generator and the regression test, so
the manuscript can never describe a different formulation than the one executed.

For a fixed exact first-stage plan x, fixed scenario w, fixed T_rec and
s_ready > 0, the certificate is the planner's scenario recourse problem with
EVERY constraint identical, replacing only

    e_{b,T} >= s_ready * Ebar_b     by     e_{b,T} >= lambda * s_ready * Ebar_b

and maximising lambda.  lambda* >= 1  <=>  that fixed-plan, fixed-scenario
recourse is feasible.  It is NOT a statement about global investment
feasibility, nor about optimality of x, nor a universal threshold.
"""
import pulp
from itertools import combinations
from scenario import EVENT
import robust_planner_v3 as rp


def all_subsets(scen, Gamma=2):
    cl = list(scen["clusters"].keys())
    out = []
    for g in range(0, min(Gamma, len(cl)) + 1):
        out += list(combinations(cl, g))
    return out


def lambda_for_scenario(feeder, scen, plan_exact, subset, Trec_steps, s_ready,
                        latency=2, Gamma=2, relax=None, return_exact_traj=False,
                        **build_kw):
    """max lambda for ONE scenario, joint event+recovery, plan pinned.
    return_exact_traj=True additionally returns the FULL SOLVER-PRECISION
    lambda-optimal trajectory (verification-only; never rounded)."""
    relax = relax or {}
    sc = dict(scen)
    if "branch" in relax:
        sc["branch_limits_MVA"] = {k: v * relax["branch"]
                                   for k, v in scen["branch_limits_MVA"].items()}
    if "substation" in relax:
        sc["Ssub_MVA"] = scen["Ssub_MVA"] * relax["substation"]
    prev = EVENT.get("n_recovery")
    EVENT["n_recovery"] = Trec_steps
    try:
        prob, Cp, V, traj, atk, T, lE, th = rp._build(
            feeder, sc, 1.0, Gamma, latency, "A", s_ready, 0.0,
            fix_plan=plan_exact, only_attacks=[subset], readiness_lambda=True,
            **build_kw)
        prob.sense = pulp.LpMaximize
        prob += V["lam"]
        prob.solve(pulp.PULP_CBC_CMD(msg=0))
        st = pulp.LpStatus[prob.status]
        lam = V["lam"].value() if st == "Optimal" else None
        if not return_exact_traj:
            return lam, st
        if st != "Optimal":
            return lam, st, None
        d = traj[tuple(subset)]
        cand = list(plan_exact["Pbar"].keys())
        clusters = list(scen["clusters"].keys())
        ex = {"lambda": lam, "T": T, "Tev": EVENT["n_periods"],
              "attacked": list(subset), "latency": latency,
              "pdis": {f"{b}_{t}": (d["pdis"][(b, t)].value() or 0.0) for b in cand for t in range(T)},
              "pch":  {f"{b}_{t}": (d["pch"][(b, t)].value() or 0.0) for b in cand for t in range(T)},
              "e":    {f"{b}_{t}": (d["e"][(b, t)].value() or 0.0) for b in cand for t in range(T + 1)},
              "srv_leg": {f"{j}_{t}": (d["srv_leg"][(j, t)].value() or 0.0) for j in clusters for t in range(T)},
              "srv_cy":  {f"{j}_{t}": (d["srv_cy"][(j, t)].value() or 0.0) for j in clusters for t in range(T)},
              "cur_leg": {f"{j}_{t}": (d["cur_leg"][(j, t)].value() or 0.0) for j in clusters for t in range(T)},
              "prec":    {f"{j}_{t}": (d["prec"][(j, t)].value() or 0.0) for j in clusters for t in range(T)},
              "d":       {f"{j}_{t}": (d["d"][(j, t)].value() or 0.0) for j in clusters for t in range(T + 1)}}
        # solver-returned network state (no rounding) for non-vacuous independent replay
        nv = d.get("netvars", {})
        ex["P_exact"] = {f"{k}_{t}": (nv[t]["P"][k].value() or 0.0)
                         for t in nv for k in nv[t]["P"]}
        ex["Q_exact"] = {f"{k}_{t}": (nv[t]["Q"][k].value() or 0.0)
                         for t in nv for k in nv[t]["Q"]}
        ex["v_exact"] = {f"{i}_{t}": (nv[t]["v"][i].value() or 0.0)
                         for t in nv for i in nv[t]["v"]}
        return lam, st, ex
    finally:
        if prev is not None:
            EVENT["n_recovery"] = prev


EPS_LAMBDA = 1e-7   # INACTIVE fallback only; the active analysis pins lambda by equality


def face_range(feeder, scen, plan_exact, subset, Trec_steps, s_ready, metric, sense,
               lambda_star, latency=2, Gamma=2, relax=None, exact_face=True,
               eps_lambda=None, **build_kw):
    """min/max of one aggregate metric over the SOLVER-PINNED optimal face, using the
    SAME joint certificate model (same fixed plan, scenario, dynamics, network).
    ACTIVE semantics (exact_face=True, the default): lambda is fixed by EQUALITY to
    the full solver-returned lambda*; no epsilon relaxation is used.
    The epsilon form (exact_face=False) is retained only as an INACTIVE fallback.
    Note: lambda* is a finite-precision solver optimum, so 'solver-pinned' is used
    rather than any claim of exact arithmetic."""
    sc = dict(scen)
    if relax and "branch" in relax:
        sc["branch_limits_MVA"] = {k: v*relax["branch"] for k, v in scen["branch_limits_MVA"].items()}
    if relax and "substation" in relax:
        sc["Ssub_MVA"] = scen["Ssub_MVA"] * relax["substation"]
    prev = EVENT.get("n_recovery"); EVENT["n_recovery"] = Trec_steps
    try:
        prob, Cp, V, traj, atk, T, lE, th = rp._build(
            feeder, sc, 1.0, Gamma, latency, "A", s_ready, 0.0, fix_plan=plan_exact,
            only_attacks=[subset], readiness_lambda=True, **build_kw)
        if exact_face:
            prob += V["lam"] == lambda_star          # EXACT optimal face
        else:
            prob += V["lam"] >= lambda_star - (EPS_LAMBDA if eps_lambda is None else eps_lambda)
        d = traj[tuple(subset)]
        Tev = EVENT["n_periods"]
        cand = list(plan_exact["Pbar"].keys())
        dt = EVENT["dt_min"]/60.0
        if metric == "Dev":
            expr = pulp.lpSum(d["pdis"][(b, t)] for b in cand for t in range(Tev))*dt
        elif metric == "SoC":
            expr = pulp.lpSum(d["e"][(b, Tev)] for b in cand)
        elif metric == "Erec":
            expr = pulp.lpSum(d["pch"][(b, t)] for b in cand for t in range(Tev, T))*dt
        else:
            raise ValueError(metric)
        prob.sense = pulp.LpMinimize if sense == "min" else pulp.LpMaximize
        prob += expr
        prob.solve(pulp.PULP_CBC_CMD(msg=0))
        st = pulp.LpStatus[prob.status]
        return (pulp.value(expr) if st == "Optimal" else None), st
    finally:
        if prev is not None: EVENT["n_recovery"] = prev


def worst_lambda(feeder, scen, plan_exact, Trec_steps, s_ready,
                 latency=2, Gamma=2, relax=None, **build_kw):
    """min over all admissible scenarios of lambda*. Returns (worst, scenario, per_scenario)."""
    worst, ws, per = 1e9, None, {}
    for a in all_subsets(scen, Gamma):
        l, st = lambda_for_scenario(feeder, scen, plan_exact, a, Trec_steps,
                                    s_ready, latency, Gamma, relax, **build_kw)
        per[str(a)] = {"lambda": None if l is None else round(l, 6), "status": st}
        if l is None:
            return None, a, per
        if l < worst:
            worst, ws = l, a
    return worst, ws, per
