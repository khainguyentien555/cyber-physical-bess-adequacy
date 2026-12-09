"""
Recompute every manuscript-cited quantity from a set of canonical artifacts.

Input: an artifact directory laid out like ``workflow/results/current`` (the
frozen reference set by default, or a freshly regenerated workspace), the
study configuration and the exported-model reference optima.

The derivations follow the authors' manuscript value-filling script
(``submission_v2/manuscript/fill_values.py`` in the research snapshot, not
redistributed because it operates on the manuscript template) but return raw
numbers rather than formatted strings, so that the anchor validator can apply
the printed-precision rule itself. A handful of quantities printed only in the
December 2026 manuscript (linearised boundary voltage, AC-minus-linear voltage
gap, Table II and Table III rows) are added explicitly.

No value in this module is typed by hand: each one is read from, or computed
from, an artifact field. Keys are referenced by data/published/manuscript_anchors.csv.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml


def _j(cur: Path, name: str):
    with open(cur / name, encoding="utf-8") as fh:
        return json.load(fh)


def compute_all(cur: Path, config_yml: Path, reference_optima: Path) -> dict:
    cur = Path(cur)
    R = _j(cur, "registry_v4.json")
    S = R["crossfeeder_latency_readiness_surface"]
    EIC = _j(cur, "eic_supplementary.json")
    IR = _j(cur, "independent_replay.json")
    OF = _j(cur, "optimal_face_analysis.json")["ranges"]
    GA = _j(cur, "global_mechanism_ablation.json")["IEEE33"]["ablation"]
    CAP = _j(cur, "boundary_cap_audit.json")
    L = {f: _j(cur, f"lambda_curve_{f}.json")["curve"] for f in ("IEEE33", "IEEE69")}
    cfg = yaml.safe_load(open(config_yml, encoding="utf-8"))
    cms = _j(cur, "cost_model_sourced.json")
    cost = cms["_sources"]
    ref = json.load(open(reference_optima, encoding="utf-8"))
    Q: dict = {}

    for f, t in (("IEEE33", "33"), ("IEEE69", "69")):
        lo, hi = S[f]["ready_0.2"], S[f]["ready_0.8"]
        Q[f"P{t}"] = lo[-1]["P"]
        Q[f"Esat{t}"] = lo[-1]["E"]
        Q[f"Ehi{t}"] = hi[-1]["E"]
        Q[f"AMP{t}"] = hi[-1]["E"] / lo[-1]["E"]
        Q[f"AMPlow{t}"] = hi[1]["E"] / lo[1]["E"]
        # certificate slope: least-squares line through the origin on the
        # uncensored points (lambda below the 1/s_ready ceiling)
        pts = [(x["Trec_min"], x["worst_lambda"]) for x in L[f] if x["worst_lambda"] < 1 / 0.9 - 1e-6]
        k = sum(a * b for a, b in pts) / sum(a * a for a, _ in pts)
        Q[f"K{t}"] = k
        # ordinary least-squares intercept on the same points (manuscript: zero to within 1e-6)
        n_ = len(pts); mx = sum(a for a, _ in pts) / n_; my = sum(b for _, b in pts) / n_
        slope_ols = sum((a - mx) * (b - my) for a, b in pts) / sum((a - mx) ** 2 for a, _ in pts)
        Q[f"INT{t}"] = abs(my - slope_ols * mx)
        Q[f"X{t}"] = 1 / k
        Q[f"TB{t}"] = R["recovery_boundaries"][f]["global_min_min"]
        Q[f"TBm{t}"] = R["recovery_boundaries"][f]["global_min_min"] - 5
        row = [r for r in CAP[f]["rows"] if r["feasible"] and r["caps"] == "normal"][0]["normal_cap_utilisation"]
        Q[f"UP{t}"] = row["u_P"]
        Q[f"UE{t}"] = row["u_E"]
        ss = R["ac_single_site_audit"][f]
        Q[f"SSb{t}"] = int(ss["least_violating_bus"]) + 1
        Q[f"SSm{t}"] = ss["least_violating_bus_margin"]
        Q[f"NB{t}"] = ss["n_buses_tested"]
        Q[f"INJmax{t}"] = R["ac_single_site_audit"][f]["injection_range_MW"][1]
        Q[f"REFINE{t}"] = "yes" if "refinement to 1e-4 MW" in R["ac_single_site_audit"][f]["method"] else "no"
        rows_ = CAP[f]["rows"]
        same = True
        for tm in {r["Trec_min"] for r in rows_}:
            nrm = [r for r in rows_ if r["Trec_min"] == tm and r["caps"] == "normal"][0]
            hug = [r for r in rows_ if r["Trec_min"] == tm and r["caps"] == "huge"][0]
            same &= nrm["feasible"] == hug["feasible"] and (not nrm["feasible"] or (
                nrm["first_stage_exact"] == hug["first_stage_exact"]))
        Q[f"CAPsame{t}"] = "yes" if same else "no"
    Q["CAPhugeP"] = CAP["huge_caps"]["PMAX_MW_per_site"]
    Q["CAPhugeE"] = CAP["huge_caps"]["EMAX_MWh_per_site"]

    lc = {f: {x["Trec_min"]: x["worst_lambda"] for x in L[f]} for f in L}
    Q["L33a"], Q["L33b"] = lc["IEEE33"][55], lc["IEEE33"][60]
    Q["L69a"], Q["L69b"] = lc["IEEE69"][70], lc["IEEE69"][75]

    B = {b["multiplier"]: b["boundary_min"] for b in EIC["B_rating_dependence"]}
    Q["RB09"], Q["RB10"], Q["RB11"] = B[0.9], B[1.0], B[1.1]

    A = EIC["A_latency_benchmark"]
    a0 = [r for r in A if r["design_tau_min"] == 0]
    Q["BE0"] = a0[0]["design_E"]
    Q["BNEED10"] = [r for r in a0 if r["true_tau_min"] == 10][0]["required_E_at_true_tau"]
    Q["BENCH_infeasible_all_positive"] = "yes" if all(
        not r["replay_feasible"] for r in a0 if r["true_tau_min"] > 0) else "no"
    Q["BENCH_feasible_iff_true_le_design"] = "yes" if all(
        r["replay_feasible"] == (r["true_tau_min"] <= r["design_tau_min"]) for r in A) else "no"

    C = EIC["C_boundary_branch_loading"]
    U = C["branch_utilisation"]
    ev, rc = C["representative_event_branch"], C["representative_recovery_branch"]
    Q["BRev"] = U[ev]["to"] + 1
    Q["BRevU"] = U[ev]["event_max"]
    Q["BRrc"] = U[rc]["to"] + 1
    Q["BRrcU"] = U[rc]["recovery_max"]

    tau = 10
    eta, s0 = cfg["event"]["eta_dis"], cfg["event"]["soc0"]
    Q["DUR"] = tau / (eta * s0)
    for b, v in C["sites"].items():
        bus = int(b) + 1
        Q[f"site{bus}.P"] = v["P"]
        Q[f"site{bus}.E"] = v["E"]
        Q[f"site{bus}.dur"] = 60 * v["E"] / v["P"]
    Q["sites.buses"] = ",".join(str(int(b) + 1) for b in sorted(C["sites"], key=int))

    Q["LAM"] = IR["worst_lambda"]
    Q["RES"] = IR["replay"]["_summary"]["max_equality_residual"]
    Q["RES_x1e8"] = Q["RES"] * 1e8
    ac = IR["same_trajectory_ac"]
    Q["ACS"] = ac["timesteps_checked"]
    Q["ACV"] = ac["worst_Vmin"]
    Q["AC_nonconverged"] = ac["nonconverged"]
    Q["AC_hard_violations"] = ac["hard_violations"]
    Q["LINV"] = IR["replay"]["voltage_bounds"]["vmin"]
    Q["VGAP"] = IR["replay"]["voltage_bounds"]["vmin"] - ac["worst_Vmin"]
    bat = R["ac_certification_full"]["_summary"]
    Q["BAT"] = bat["total_operating_points_checked"]
    Q["BAV"] = bat["total_hard_violations"]
    nfam = 0
    for k, v in IR["replay"].items():
        if k.startswith("_"):
            continue
        nfam += 1
        if "max_abs_equality_residual" in v:
            Q[f"fam.{k}"] = v["max_abs_equality_residual"]
            Q[f"famtype.{k}"] = "Eq."
        else:
            Q[f"fam.{k}"] = v["max_inequality_violation"]
            Q[f"famtype.{k}"] = "Ineq."
    Q["NFAM"] = nfam

    for ck, t in (("normal", "N"), ("event_x10", "E"), ("recovery_x10", "R")):
        for m in ("Dev", "SoC", "Erec"):
            lo_, hi_ = [float(x) for x in OF[ck][m + "_exact"]]
            Q[f"{t}{m}lo"], Q[f"{t}{m}hi"] = lo_, hi_

    Q["GAev"] = GA["branch_EVENT_only_x10"]["cost"]
    Q["GArc"] = GA["branch_RECOVERY_only_x10"]["cost"]
    Q["GAboth"] = GA["branch_BOTH_x10"]["cost"]
    for k in ("baseline", "zero_backlog", "voltage_relax_0.10pu", "substation_x10", "recovery_pch_x10",
              "branch_EVENT_only_x10", "branch_RECOVERY_only_x10", "branch_BOTH_x10"):
        Q[f"GAfeas.{k}"] = "feasible" if GA[k]["global_planning_feasible"] else "infeasible"

    cs = R["cost_sensitivity_and_value_of_latency"]
    tc = [v["tau_crit_min"] for v in cs["cost_sensitivity"].values()]
    Q["TCmin"], Q["TCmax"] = min(tc), max(tc)
    Q["CRF"] = cost["CRF"]
    Q["CP"] = cost["derived_power_kUSD_per_MW_yr"]
    Q["CE"] = cost["derived_energy_kUSD_per_MWh_yr"]
    pc = cms["planning_coefficients"]
    Q["first_stage_identical"] = "yes" if cms["first_stage_identical_planning_vs_sourced"] else "no"
    Q["PPL"], Q["EPL"] = pc["bess_power_kUSD_per_MW_yr"], pc["bess_energy_kUSD_per_MWh_yr"]
    Q["SPL"], Q["CPL"] = pc["bess_site_kUSD_yr"], pc["curt_kUSD_per_MW_yr"]
    Q["TCP"] = cms["sourced_NREL_CRF"]["tau_crit_min"]
    Q["TCP_planning"] = cms["provisional"]["tau_crit_min"]
    Q["COST33"] = ref["ieee33_base_tau10_ready02"]["objective_kUSD_per_yr"]
    for n, t in (("ieee33_base_tau10_ready02", "33"), ("ieee69_boundary_tau10_ready09_trec75", "69")):
        Q[f"NV{t}"], Q[f"NC{t}"] = ref[n]["n_variables"], ref[n]["n_constraints"]
    Q["SOLVE"] = max(x["pass1_solve_s"] for x in R["scalability"]["rows"])
    Q["PMAX"] = cfg["planning"]["PMAX_MW"]
    Q["EMAX"] = cfg["planning"]["EMAX_MWh"]
    Q["MARGIN"] = cfg["planning"]["ac_branch_margin"]
    Q["HEAD"] = cfg["thermal"]["headroom"]
    Q["S0"], Q["ETA"] = s0, eta

    for fk, t in (("IEEE33", "33"), ("IEEE69", "69")):
        rows = {r["multiplier"]: r for r in _j(cur, f"rating_law_{fk}.json")["rows"].values()}
        Q[f"RLmin{t}"], Q[f"RLmax{t}"] = min(rows), max(rows)
        Q[f"C{t}a"] = rows[0.9]["T_star_continuous_min"]
        Q[f"C{t}b"] = rows[1.1]["T_star_continuous_min"]
        ms = sorted(rows)
        T = [rows[m]["T_star_continuous_min"] for m in ms]
        Q[f"RLint{t}"] = max(abs(rows[m]["intercept"]) for m in ms)
        Q[f"RLcell{t}"] = "yes" if all(rows[m]["global_boundary_min"] - 5 < rows[m]["T_star_continuous_min"]
                                       <= rows[m]["global_boundary_min"] + 1e-6 for m in ms) else "no"
        Q[f"RL{t}_monotone_decreasing"] = "yes" if all(b < a for a, b in zip(T, T[1:])) else "no"
        sl = [(T[i + 1] - T[i]) / (ms[i + 1] - ms[i]) for i in range(len(T) - 1)]
        Q[f"RL{t}_convex"] = "yes" if all(s2 >= s1 - 1e-6 for s1, s2 in zip(sl, sl[1:])) else "no"
        Sc = _j(cur, f"slack_criterion_{fk}.json")
        crit = [x for x in Sc["tests"] if x["set"] == "crit"][0]
        Q[f"CRIT{t}"] = ",".join(str(b) for b in crit["critical_to_bus"])
        Q[f"NR{t}"] = Sc["random"][0]["n_rest"]
        Q[f"ND{t}"] = sum(d["boundary_unchanged"] for d in Sc["random"])
        Q[f"NDall{t}"] = len(Sc["random"])
        Q[f"CRITreprod{t}"] = "yes" if all(x["global_boundary_min"] == rows[x["m"]]["global_boundary_min"]
                                            for x in Sc["tests"] if x["set"] == "crit") else "no"
        Q[f"RESTunch{t}"] = "yes" if all(x["global_boundary_min"] == Sc["nominal_boundary_min"]
                                          for x in Sc["tests"] if x["set"] == "rest" and x["m"] in (0.9, 1.1)) else "no"
        crit_set = set(crit["critical_set"])
        Ld = Sc["loading"]
        rest_slack = [1 - max(v["event_max"], v["recovery_max"]) for k, v in Ld.items() if int(k) not in crit_set]
        Q[f"SLKrest{t}"] = min(rest_slack)
        Q[f"SLKrest_gt_delta{t}"] = "yes" if min(rest_slack) > crit["delta"] else "no"
        Q[f"NCRITnonsite{t}"] = sum(1 for k, v in Ld.items() if int(k) in crit_set and not v["site_feeding"]
                                    and 1 - max(v["event_max"], v["recovery_max"]) < crit["delta"])
        Q[f"DRAWlo{t}"], Q[f"DRAWhi{t}"] = Sc["random"][0]["range"]
        out_ = [x for x in Sc["tests"] if x["set"] == "rest" and abs(1 - x["m"]) > x["delta"] + 1e-9]
        if out_:
            Q[f"OUT{t}"] = out_[0]["global_boundary_min"]
    return Q


def default_paths(root: Path) -> tuple[Path, Path, Path]:
    return (root / "results" / "reference" / "current",
            root / "workflow" / "config" / "config.yml",
            root / "workflow" / "submission_v2" / "model" / "reference_optima.json")
