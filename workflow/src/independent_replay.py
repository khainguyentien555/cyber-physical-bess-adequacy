"""
independent_replay.py
INDEPENDENT verifier of a solver-returned trajectory.

It does NOT call robust_planner_v3._build() and does NOT reuse any optimisation
constraint object. It re-derives the feeder topology from the raw network data and
re-evaluates every physical relation from the exported solver values, reporting
max_abs_equality_residual and max_inequality_violation per constraint family.
"""
import numpy as np

TOL_EQ = 1e-6      # equality residual tolerance (MW / MWh / p.u.^2)
TOL_INEQ = 1e-6    # default inequality violation tolerance
# Family-specific tolerances where the MODEL itself declares a slack. The planner
# imposes d[j,T] <= 1e-4, so the verifier must not apply a stricter bound than the
# constraint that was actually solved.
MODEL_BACKLOG_BOUND = 1e-4   # the planner's own constraint bound d[j,T] <= 1e-4
TOL_FAMILY = {}              # no family-specific verifier tolerances remain
C8 = np.cos(np.pi/8); S2 = np.sqrt(2.0)


def _topology(feeder):
    """Rebuilt here independently of the planner's helper."""
    parent = [-1]*feeder.n; parent_br = [-1]*feeder.n
    children = {i: [] for i in range(feeder.n)}
    adj = {i: [] for i in range(feeder.n)}
    for k in range(feeder.nbr):
        if feeder.base_closed[k]:
            a, b = feeder.br_from[k], feeder.br_to[k]
            adj[a].append((b, k)); adj[b].append((a, k))
    seen = [False]*feeder.n; st = [feeder.slack]; seen[feeder.slack] = True; order = []
    while st:
        u = st.pop(); order.append(u)
        for (v, k) in adj[u]:
            if not seen[v]:
                seen[v] = True; parent[v] = u; parent_br[v] = k
                children[u].append((v, k)); st.append(v)
    return parent, parent_br, children, order


def replay(feeder, scen, plan_exact, traj, event, limits, ac_margin, Tev, T):
    """Return a dict of residuals/violations per constraint family."""
    dt = event["dt_min"]/60.0
    eta_c, eta_d = event["eta_ch"], event["eta_dis"]
    soc0, s_ready = event["soc0"], traj["s_ready"]
    cand = list(plan_exact["Pbar"].keys())
    clusters = list(scen["clusters"].keys())
    parent, parent_br, children, order = _topology(feeder)
    Sbase = feeder.baseMVA
    R = {}

    g = lambda d, k: float(traj[d].get(k, 0.0))

    # --- SoC recursion + initial state + capacity bounds ---
    r = 0.0
    for b in cand:
        r = max(r, abs(g("e", f"{b}_0") - soc0*plan_exact["Ebar"][b]))
        for t in range(T):
            lhs = g("e", f"{b}_{t+1}")
            rhs = g("e", f"{b}_{t}") + eta_c*g("pch", f"{b}_{t}")*dt - g("pdis", f"{b}_{t}")*dt/eta_d
            r = max(r, abs(lhs - rhs))
    R["soc_recursion"] = {"max_abs_equality_residual": r}
    v = 0.0
    for b in cand:
        for t in range(T+1):
            v = max(v, g("e", f"{b}_{t}") - plan_exact["Ebar"][b])
    R["soc_capacity"] = {"max_inequality_violation": max(v, 0.0)}

    # --- converter limits and event/recovery exclusivity ---
    vp = vx = 0.0
    for b in cand:
        for t in range(T):
            vp = max(vp, g("pdis", f"{b}_{t}") - plan_exact["Pbar"][b],
                     g("pch", f"{b}_{t}") - plan_exact["Pbar"][b])
            if t < Tev: vx = max(vx, g("pch", f"{b}_{t}"))       # charge-free in event
            else:       vx = max(vx, g("pdis", f"{b}_{t}"))      # discharge-free in recovery
    R["converter_limits"] = {"max_inequality_violation": max(vp, 0.0)}
    R["event_recovery_exclusivity"] = {"max_inequality_violation": max(vx, 0.0)}

    # --- EV service split and backlog recursion ---
    rs = rb = 0.0
    for j in clusters:
        pleg = scen["clusters"][j]["P_ev0"]
        rb = max(rb, abs(g("d", f"{j}_0")))
        for t in range(T):
            rs = max(rs, abs(g("srv_leg", f"{j}_{t}") + g("cur_leg", f"{j}_{t}")
                             - (pleg + (g("prec", f"{j}_{t}") if t >= Tev else 0.0))))
            rb = max(rb, abs(g("d", f"{j}_{t+1}") - (g("d", f"{j}_{t}")
                             + (pleg - g("srv_leg", f"{j}_{t}"))*dt)))
    R["ev_service_balance"] = {"max_abs_equality_residual": rs}
    R["backlog_recursion"] = {"max_abs_equality_residual": rb}
    _maxb = max(g("d", f"{j}_{T}") for j in clusters)
    R["terminal_backlog"] = {"max_terminal_backlog": _maxb,
                             "model_upper_bound": MODEL_BACKLOG_BOUND,
                             "max_inequality_violation": max(_maxb - MODEL_BACKLOG_BOUND, 0.0),
                             "note": ("d[j,T] <= 1e-4 is a MODEL CONSTRAINT with a nonzero upper "
                                      "bound, not a numerical tolerance; violation is measured "
                                      "against that bound")}

    # --- network: injections, radial P/Q balance, voltage recursion, thermal ---
    clbus = {scen["clusters"][j]["bus"]: j for j in clusters}
    candset = set(cand)
    rP = rQ = rV = 0.0; vS = vSub = 0.0; vmin, vmax = 9.9, -9.9
    for t in range(T):
        P = {}; Q = {}
        for i in reversed(order):                       # leaves -> root, independent sweep
            if i == feeder.slack: continue
            pinj = -feeder.Pd[i]; qinj = -feeder.Qd[i]
            if i in candset:
                pinj += g("pdis", f"{i}_{t}") - g("pch", f"{i}_{t}")
            if i in clbus:
                j = clbus[i]
                s = g("srv_leg", f"{j}_{t}") + g("srv_cy", f"{j}_{t}")
                pinj -= s; qinj -= s*scen["clusters"][j]["tan_phi"]
            k = parent_br[i]
            P[k] = sum(P[kk] for (_, kk) in children[i]) - pinj
            Q[k] = sum(Q[kk] for (_, kk) in children[i]) - qinj
        # NON-VACUOUS: compare against the solver-returned network state
        assert "P_exact" in traj and "v_exact" in traj, \
            "solver network state not exported - network replay would be vacuous"
        for k in P:
            rP = max(rP, abs(P[k] - g("P_exact", f"{k}_{t}")))
            rQ = max(rQ, abs(Q[k] - g("Q_exact", f"{k}_{t}")))
        # voltage recursion from the slack downward
        vsq = {feeder.slack: limits["Vslack"]**2}
        for i in order:
            if i == feeder.slack: continue
            k = parent_br[i]
            vsq[i] = vsq[parent[i]] - 2*(feeder.r_pu[k]*P[k] + feeder.x_pu[k]*Q[k])/Sbase
            rV = max(rV, abs(vsq[i] - g("v_exact", f"{i}_{t}")))
            vv = np.sqrt(max(vsq[i], 0.0)); vmin = min(vmin, vv); vmax = max(vmax, vv)
        # octagonal thermal + substation, re-derived independently
        for k in P:
            S = ac_margin*scen["branch_limits_MVA"].get(k, 10.0)*traj.get("bm", {}).get(str(t), 1.0)
            rr = C8*S
            vS = max(vS, abs(P[k]) - rr, abs(Q[k]) - rr,
                     abs(P[k] + Q[k]) - S2*rr, abs(P[k] - Q[k]) - S2*rr)
        head = [kk for (_, kk) in children[feeder.slack]]
        Ph = sum(P[kk] for kk in head); Qh = sum(Q[kk] for kk in head)
        rr = C8*ac_margin*scen["Ssub_MVA"]
        vSub = max(vSub, abs(Ph) - rr, abs(Qh) - rr,            # Q-only facet included
                   abs(Ph + Qh) - S2*rr, abs(Ph - Qh) - S2*rr)
    R["branch_flow_balance"] = {"max_abs_equality_residual": max(rP, rQ)}
    R["voltage_recursion"] = {"max_abs_equality_residual": rV}
    R["branch_thermal_octagon"] = {"max_inequality_violation": max(vS, 0.0)}
    R["substation_octagon"] = {"max_inequality_violation": max(vSub, 0.0)}
    R["voltage_bounds"] = {"max_inequality_violation":
                           max(limits["Vmin"] - vmin, vmax - limits["Vmax"], 0.0),
                           "vmin": round(vmin, 6), "vmax": round(vmax, 6)}

    # --- per-site terminal readiness ---
    rd = rc = 0.0
    lam = float(traj.get("lambda", 1.0))
    for b in cand:
        if plan_exact["Ebar"][b] > 1e-12:
            rd = max(rd, s_ready*plan_exact["Ebar"][b] - g("e", f"{b}_{T}"))
            rc = max(rc, lam*s_ready*plan_exact["Ebar"][b] - g("e", f"{b}_{T}"))
    R["original_terminal_readiness"] = {"max_inequality_violation": max(rd, 0.0)}
    R["certificate_terminal_margin"] = {"max_inequality_violation": max(rc, 0.0),
                                        "lambda_star": lam,
                                        "note": "e_bT >= lambda* * s_ready * Ebar_b"}

    # --- cyber/legitimate service semantics and non-negativity ---
    vs = vneg = 0.0
    atk = set(traj.get("attacked", []))
    lat = int(traj.get("latency", 0))
    for j in clusters:
        cl = scen["clusters"][j]; pleg = cl["P_ev0"]
        pcy = cl["P_cap"] - cl["P_ev0"] if j in atk else 0.0
        Cc = plan_exact["Cc"].get(j, 0.0)
        for t in range(T):
            sl, sc = g("srv_leg", f"{j}_{t}"), g("srv_cy", f"{j}_{t}")
            cg, pr = g("cur_leg", f"{j}_{t}"), g("prec", f"{j}_{t}")
            vneg = max(vneg, -sl, -sc, -cg, -pr, -g("pdis", f"{list(cand)[0]}_{t}"))
            vs = max(vs, sl + sc - cl["P_cap"])            # combined charger cap
            if t < Tev:
                vs = max(vs, abs(pr), sc - pcy, sl - pleg)  # no catch-up during the event
                if t < lat and j in atk:
                    vs = max(vs, abs(sc - pcy), abs(cg))    # locked: full excess, no correction
                else:
                    vs = max(vs, cg - Cc, (pcy - sc) - Cc, cg + (pcy - sc) - Cc)
            else:
                vs = max(vs, abs(sc), abs(cg),              # attack over, no correction
                         abs(sl - (pleg + pr)), pr - (cl["P_cap"] - pleg))
    R["cyber_service_semantics"] = {"max_inequality_violation": max(vs, 0.0)}
    R["non_negativity"] = {"max_inequality_violation": max(vneg, 0.0)}

    worst_eq = max([v.get("max_abs_equality_residual", 0.0) for v in R.values()])
    fails = [k for k, v in R.items()
             if v.get("max_abs_equality_residual", 0.0) > TOL_EQ
             or v.get("max_inequality_violation", 0.0) > TOL_FAMILY.get(k, TOL_INEQ)]
    worst_ineq_rel = max([v.get("max_inequality_violation", 0.0) / TOL_FAMILY.get(k, TOL_INEQ)
                          for k, v in R.items()])
    R["_summary"] = {"max_equality_residual": worst_eq,
                     "worst_inequality_over_its_tolerance": worst_ineq_rel,
                     "tol_eq": TOL_EQ, "tol_ineq_default": TOL_INEQ,
                     "family_tolerances": TOL_FAMILY,
                     "failing_families": fails,
                     "PASS": bool(worst_eq <= TOL_EQ and not fails)}
    return R
