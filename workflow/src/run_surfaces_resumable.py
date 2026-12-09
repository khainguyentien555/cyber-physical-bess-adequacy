"""
run_surfaces_resumable.py <artifact>
Checkpointed generators for the planning surfaces cited by the manuscript:
  crossfeeder_surface   installed P, E, C versus latency at three readiness levels, both feeders
  trec_ready_matrix     IEEE33 T_rec x s_ready matrix, canonical lexicographic recourse
  cost_surface_vol      IEEE33 cost-multiplier sensitivity, readiness surface, value of latency
  cost_model_sourced    planning coefficients versus NREL/CRF coefficients from config/cost_model.yml
Run the same command repeatedly until it prints COMPLETE.
"""
import os, sys, yaml
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp
from resumable import Resumable, ROOT

LATS = [0, 1, 2, 3, 4, 5]
BASE_COST = dict(rp.COST); BASE_EVENT = dict(EVENT)
F = dict(zip(("IEEE33", "IEEE69"), load_feeders(os.path.join(ROOT, "data"))))
SC = {k: evcs_scenario(v) for k, v in F.items()}


def restore():
    rp.COST = dict(BASE_COST)
    for k in BASE_EVENT: EVENT[k] = BASE_EVENT[k]


def plan_row(fk, lat, sr, cost=None, lat_key="lat"):
    try:
        if cost: rp.COST.update(cost)
        r = rp.solve_v3(F[fk], SC[fk], 1.0, 2, latency=lat, arch="A", lex=False, soc_ready=sr)
    finally:
        restore()
    if not r["feasible"]:
        return {lat_key: lat * 5, "status": "INFEASIBLE"}
    p = r["plan"]
    return {lat_key: lat * 5, "cost": r["cost"], "P": round(sum(p["Pbar"].values()), 3),
            "E": round(sum(p["Ebar"].values()), 3), "C": round(sum(p["Cc"].values()), 3),
            "sites": sum(p["y"].values())}


def tau_crit(rows):
    c0 = rows[0].get("C")
    if c0 is None or c0 < 1e-4: return None
    for r in rows:
        if "C" in r and r["C"] < 0.9 * c0: return r["lat_min"]
    return None


MULT = {"base": {}, "curt_x0.5": {"curt_kUSD_per_MW_yr": 0.5}, "curt_x2": {"curt_kUSD_per_MW_yr": 2.0},
        "curt_x4": {"curt_kUSD_per_MW_yr": 4.0},
        "bess_x0.5": {"bess_power_kUSD_per_MW_yr": 0.5, "bess_energy_kUSD_per_MWh_yr": 0.5},
        "bess_x2": {"bess_power_kUSD_per_MW_yr": 2.0, "bess_energy_kUSD_per_MWh_yr": 2.0}}


def scaled_cost(base, mult):
    return {k: base[k] * m for k, m in mult.items()}


def sourced_coefficients():
    cm = yaml.safe_load(open(os.path.join(ROOT, "config", "cost_model.yml")))
    r, n = cm["financial"]["discount_rate"], cm["financial"]["lifetime_years"]
    crf = r * (1 + r) ** n / ((1 + r) ** n - 1)
    cap = cm["bess_capex"]
    P = cap["power_USD_per_kW"] * 1000 * crf / 1000 + cap["fom_USD_per_kW_yr"]
    E = cap["energy_USD_per_kWh"] * 1000 * crf / 1000
    src = {"discount_rate": r, "lifetime_years": n, "CRF": round(crf, 5),
           "bess_power_USD_per_kW": cap["power_USD_per_kW"], "bess_energy_USD_per_kWh": cap["energy_USD_per_kWh"],
           "fom_USD_per_kW_yr": cap["fom_USD_per_kW_yr"],
           "derived_power_kUSD_per_MW_yr": round(P, 2), "derived_energy_kUSD_per_MWh_yr": round(E, 2),
           "site_kUSD_yr": cap["site_interconnection_kUSD_yr"],
           "source": "NREL, Cost Projections for Utility-Scale Battery Storage: 2025 Update (2024 base year), power/energy split",
           "fom_source": "NREL ATB 2024 utility-scale battery, 4-hour FOM range, midpoint",
           "lifetime_source": "NREL ATB 2024",
           "assumptions": "discount rate, FOM midpoint, site cost and correction availability payment are assumptions"}
    coeff = {"bess_power_kUSD_per_MW_yr": P, "bess_energy_kUSD_per_MWh_yr": E,
             "bess_site_kUSD_yr": cap["site_interconnection_kUSD_yr"]}
    return src, coeff


if __name__ == "__main__":
    art = sys.argv[1]
    R = Resumable(art, "src/run_surfaces_resumable.py",
                  extra_deps=["src/resumable.py"] + (["src/run_trec_ready_matrix.py"] if art == "trec_ready_matrix" else []))
    if art == "crossfeeder_surface":
        tasks = [(f"{fk}|{sr}|{l}", (lambda fk=fk, sr=sr, l=l: plan_row(fk, l, sr)))
                 for fk in ("IEEE33", "IEEE69") for sr in (0.2, 0.5, 0.8) for l in LATS]
        if R.run(tasks):
            R.finalize({fk: {f"ready_{sr}": [R.get(f"{fk}|{sr}|{l}") for l in LATS] for sr in (0.2, 0.5, 0.8)}
                        for fk in ("IEEE33", "IEEE69")}, len(tasks))
    elif art == "trec_ready_matrix":
        from run_trec_ready_matrix import cell, TRECS, READY
        def one(t, s):
            try: return cell(F["IEEE33"], SC["IEEE33"], t, s)
            finally: restore()
        tasks = [(f"Trec{t}_ready{s}", (lambda t=t, s=s: one(t, s))) for t in TRECS for s in READY]
        if R.run(tasks):
            out = {"_config": {"feeder": "IEEE33", "latency_min": 10, "Gamma": 2, "rho": 1.0,
                               "recourse": "lexicographic pass-2 (canonical)"}}
            out.update({k: R.get(k) for k, _ in tasks}); R.finalize(out, len(tasks))
    elif art == "cost_surface_vol":
        tasks = [(f"F|{c}|{l}", (lambda c=c, l=l: plan_row("IEEE33", l, None, scaled_cost(BASE_COST, MULT[c]), "lat_min")))
                 for c in MULT for l in LATS]
        tasks += [(f"H|{sr}|{l}", (lambda sr=sr, l=l: plan_row("IEEE33", l, sr, None, "lat_min")))
                  for sr in (0.2, 0.5, 0.8) for l in LATS]
        if R.run(tasks):
            cs = {}
            for c in MULT:
                rows = [R.get(f"F|{c}|{l}") for l in LATS]; cs[c] = {"tau_crit_min": tau_crit(rows), "sweep": rows}
            base = cs["base"]["sweep"]
            vol = [{"from_min": base[i-1]["lat_min"], "to_min": base[i]["lat_min"],
                    "kUSD_per_yr_per_min": round((base[i]["cost"] - base[i-1]["cost"]) / 5.0, 3)}
                   for i in range(1, len(base)) if "cost" in base[i] and "cost" in base[i-1]]
            R.finalize({"cost_sensitivity": cs,
                        "surface": {f"ready_{sr}": [R.get(f"H|{sr}|{l}") for l in LATS] for sr in (0.2, 0.5, 0.8)},
                        "value_of_latency": vol, "planning_coefficients": BASE_COST}, len(tasks))
    elif art == "cost_model_sourced":
        src, coeff = sourced_coefficients()
        tasks = [(f"prov|{l}", (lambda l=l: plan_row("IEEE33", l, None, None, "lat_min"))) for l in LATS]
        tasks += [(f"src|{l}", (lambda l=l: plan_row("IEEE33", l, None, dict(coeff), "lat_min"))) for l in LATS]
        for c in ("curt_x0.5", "curt_x2", "curt_x4", "bess_x0.5", "bess_x2"):
            tasks += [(f"srcsens|{c}|{l}", (lambda c=c, l=l: plan_row("IEEE33", l, None,
                        {**coeff, **scaled_cost({**BASE_COST, **coeff}, MULT[c])}, "lat_min"))) for l in LATS]
        if R.run(tasks):
            prov = [R.get(f"prov|{l}") for l in LATS]; srcr = [R.get(f"src|{l}") for l in LATS]
            sens = {c: {"tau_crit_min": tau_crit(rows := [R.get(f"srcsens|{c}|{l}") for l in LATS]), "sweep": rows}
                    for c in ("curt_x0.5", "curt_x2", "curt_x4", "bess_x0.5", "bess_x2")}
            same = all(a.get(k) == b.get(k) for a, b in zip(prov, srcr) for k in ("P", "E", "C", "sites"))
            Ps = {r["P"] for rows in [prov, srcr] + [v["sweep"] for v in sens.values()] for r in rows if r.get("P")}
            R.finalize({"_sources": src, "planning_coefficients": BASE_COST, "sourced_coefficients": coeff,
                        "provisional": {"tau_crit_min": tau_crit(prov), "sweep": prov},
                        "sourced_NREL_CRF": {"tau_crit_min": tau_crit(srcr), "sweep": srcr},
                        "sourced_cost_sensitivity": sens,
                        "first_stage_identical_planning_vs_sourced": same,
                        "distinct_positive_power_values_all_cases": sorted(Ps)}, len(tasks))
