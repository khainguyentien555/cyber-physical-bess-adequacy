"""
run_boundary_cap_audit.py
Invalidation test: are the grid-resolved recovery boundaries artifacts of the
per-site planning caps PMAX/EMAX?

Re-solves the GLOBALLY reoptimised planning problem at the exact fail/pass grid
points under normal caps and under effectively nonbinding caps
(PMAX=100 MW/site, EMAX=500 MWh/site), holding every other assumption fixed.
The boundary is cap-free only if the fail/pass classification is unchanged AND
max_b Pbar_b << PMAX, max_b Ebar_b << EMAX at the feasible point.
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HUGE_P, HUGE_E = 100.0, 500.0
PMAX_NORMAL, EMAX_NORMAL = rp.PMAX, rp.EMAX   # config caps, captured before any override
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def audit_point(feeder, scen, tm, caps, s_ready=0.9, latency=2):
    prevP, prevE = rp.PMAX, rp.EMAX
    prev = EVENT.get("n_recovery")
    try:
        rp.PMAX, rp.EMAX = caps
        EVENT["n_recovery"] = tm // 5
        r = rp.solve_v3(feeder, scen, 1.0, 2, latency=latency, arch="A",
                        lex=False, soc_ready=s_ready)
        d = {"feeder": feeder.name, "Trec_min": tm,
             "caps": "huge" if caps[0] == HUGE_P else "normal",
             "PMAX": caps[0], "EMAX": caps[1], "feasible": bool(r["feasible"])}
        if r["feasible"]:
            pe = r["plan_exact"]
            d.update(P=round(sum(pe["Pbar"].values()), 4),
                     E=round(sum(pe["Ebar"].values()), 4),
                     C=round(sum(pe["Cc"].values()), 4), cost=r["cost"],
                     max_site_P=round(max(pe["Pbar"].values()), 4),
                     max_site_E=round(max(pe["Ebar"].values()), 4),
                     sites=[b for b, v in pe["y"].items() if v],
                     normal_cap_utilisation={
                         "u_P": round(max(pe["Pbar"].values())/PMAX_NORMAL, 6),
                         "u_E": round(max(pe["Ebar"].values())/EMAX_NORMAL, 6),
                         "P_margin_MW": round(PMAX_NORMAL - max(pe["Pbar"].values()), 6),
                         "E_margin_MWh": round(EMAX_NORMAL - max(pe["Ebar"].values()), 6)},
                     first_stage_exact={  # solver precision, NOT rounded
                         "y": {str(k): int(v) for k, v in pe["y"].items()},
                         "Pbar": {str(k): repr(v) for k, v in pe["Pbar"].items()},
                         "Ebar": {str(k): repr(v) for k, v in pe["Ebar"].items()},
                         "Cc": {k: repr(v) for k, v in pe["Cc"].items()},
                         "cost_exact": repr(r["cost_exact"])},
                     first_stage_display={
                         "Pbar": {str(k): round(v, 4) for k, v in pe["Pbar"].items()},
                         "Ebar": {str(k): round(v, 4) for k, v in pe["Ebar"].items()},
                         "Cc": {k: round(v, 4) for k, v in pe["Cc"].items()}})
        return d
    finally:
        rp.PMAX, rp.EMAX = prevP, prevE
        if prev is not None: EVENT["n_recovery"] = prev


def audit(feeder, scen, points):
    rows = []
    for tm in points:
        for caps in ((rp.PMAX, rp.EMAX), (HUGE_P, HUGE_E)):
            d = audit_point(feeder, scen, tm, caps)
            rows.append(d)
            print(f"  {feeder.name} Trec={tm:>3} caps={d['caps']:6s} "
                  f"{'FEASIBLE' if d['feasible'] else 'INFEASIBLE'}"
                  + (f"  maxP={d['max_site_P']} maxE={d['max_site_E']}" if d["feasible"] else ""))
    return rows


def verdict(rows):
    out = {}
    for tm in sorted({r["Trec_min"] for r in rows}):
        n = [r for r in rows if r["Trec_min"] == tm and r["caps"] == "normal"][0]
        h = [r for r in rows if r["Trec_min"] == tm and r["caps"] == "huge"][0]
        out[str(tm)] = {"classification_unchanged": n["feasible"] == h["feasible"],
                        "normal_feasible": n["feasible"], "huge_feasible": h["feasible"]}
    return out


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    print("=== IEEE33 ===")
    r33 = audit(f33, evcs_scenario(f33), [55, 60])
    print("=== IEEE69 ===")
    r69 = audit(f69, evcs_scenario(f69), [70, 75])
    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    out = {"huge_caps": {"PMAX_MW_per_site": HUGE_P, "EMAX_MWh_per_site": HUGE_E},
           "normal_caps": {"PMAX_MW_per_site": PMAX_NORMAL, "EMAX_MWh_per_site": EMAX_NORMAL},
           "IEEE33": {"rows": r33, "verdict": verdict(r33)},
           "IEEE69": {"rows": r69, "verdict": verdict(r69)},
           "_provenance": {"config_sha256": gen["_config_sha256"][:16],
                           "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
                           "generator_script": "src/run_boundary_cap_audit.py",
                           "generator_sha256": sha(os.path.join(ROOT, "src", "run_boundary_cap_audit.py")),
                           "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}}
    json.dump(out, open(os.path.join(ROOT, "results", "current", "boundary_cap_audit.json"), "w"), indent=2)
    print("wrote boundary_cap_audit.json")
