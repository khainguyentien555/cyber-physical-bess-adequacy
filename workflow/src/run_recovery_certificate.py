"""
run_recovery_certificate.py
PRODUCTION generator for the joint event+recovery deliverability certificate.
Uses src/recovery_certificate.py -- the SAME implementation as the regression
test, so no semantic drift between manuscript, generator and test is possible.
Writes results/current/recovery_certificate.json.
"""
import json, os, sys, hashlib, datetime
sys.path.insert(0, os.path.dirname(__file__))
from network_loader import load_feeders
from scenario import evcs_scenario, EVENT
import robust_planner_v3 as rp
from recovery_certificate import worst_lambda, all_subsets

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]
def plan_hash(pe):
    return hashlib.sha256(json.dumps(
        {k: {str(kk): round(vv, 10) for kk, vv in v.items()} if isinstance(v, dict) else v
         for k, v in sorted(pe.items())}, sort_keys=True).encode()).hexdigest()[:16]


def reference_plan(feeder, scen, Trec_steps, s_ready, latency=2):
    prev = EVENT.get("n_recovery"); EVENT["n_recovery"] = Trec_steps
    try:
        r = rp.solve_v3(feeder, scen, 1.0, 2, latency=latency, arch="A",
                        lex=True, soc_ready=s_ready)
    finally:
        EVENT["n_recovery"] = prev
    return (r["plan_exact"] if r["feasible"] else None)


def fixed_plan_recourse_feasible(feeder, scen, pe, Trec_steps, s_ready, latency=2):
    prev = EVENT.get("n_recovery"); EVENT["n_recovery"] = Trec_steps
    try:
        return rp.solve_v3(feeder, scen, 1.0, 2, latency=latency, arch="A",
                           lex=False, soc_ready=s_ready, fix_plan=pe)["feasible"]
    finally:
        EVENT["n_recovery"] = prev


def sweep(feeder, scen, pe, trec_minutes, s_ready, label=""):
    rows = []
    for tm in trec_minutes:
        w, ws, per = worst_lambda(feeder, scen, pe, tm // 5, s_ready)
        pf = fixed_plan_recourse_feasible(feeder, scen, pe, tm // 5, s_ready)
        rows.append({"Trec_min": tm,
                     "worst_lambda": None if w is None else round(w, 6),
                     "certificate_feasible": bool(w is not None and w >= 1 - 1e-6),
                     "fixed_plan_recourse_feasible": bool(pf),
                     "agree": bool((w is not None and w >= 1 - 1e-6) == pf),
                     "worst_scenario": str(ws), "per_scenario": per})
        print(f"  {label}Trec={tm:>3}min  lambda*={'INF' if w is None else round(w,4)}  "
              f"cert={'FEAS' if rows[-1]['certificate_feasible'] else 'INFEAS'}  "
              f"planner={'FEAS' if pf else 'INFEAS'}  agree={rows[-1]['agree']}  worst={ws}")
    return rows


def derive_boundary(rows):
    """First feasible 5-min grid point, derived from the rows. Never hard-coded."""
    f = [r["Trec_min"] for r in rows if r.get("certificate_feasible")]
    return min(f) if f else None


def ablation(feeder, scen, pe, Trec_steps, s_ready):
    """All eight diagnostic rows, generated through the shared worst_lambda()."""
    out = {}
    cases = [
        ("baseline",                  None,                  {}),
        ("zero_backlog",              None,                  {"no_backlog": True}),
        ("voltage_relax_0.10pu",      None,                  {"voltage_relax": 0.10}),
        ("substation_x10",            {"substation": 10.0},  {}),
        ("recovery_pch_x10",          None,                  {"pch_recovery_multiplier": 10.0}),
        ("branch_EVENT_only_x10",     None,                  {"branch_event_multiplier": 10.0}),
        ("branch_RECOVERY_only_x10",  None,                  {"branch_recovery_multiplier": 10.0}),
        ("branch_BOTH_x10",           None,                  {"branch_event_multiplier": 10.0,
                                                              "branch_recovery_multiplier": 10.0}),
    ]
    for nm, rx, kw in cases:
        w, ws, _ = worst_lambda(feeder, scen, pe, Trec_steps, s_ready, relax=rx, **kw)
        out[nm] = {"worst_lambda": None if w is None else round(w, 6),
                   "crosses_one": bool(w is not None and w >= 1 - 1e-6),
                   "worst_scenario": str(ws)}
        print(f"  {nm:26s} lambda*={'INF' if w is None else round(w,4)}"
              f"{'  <== CROSSES 1' if out[nm]['crosses_one'] else ''}")
    return out


if __name__ == "__main__":
    raise SystemExit("superseded: run src/run_recovery_certificate_resumable.py (checkpointed, same shared implementation)")
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    f33, f69 = load_feeders(d)
    out = {}

    s33 = evcs_scenario(f33)
    pe33 = reference_plan(f33, s33, 12, 0.9)
    print("=== IEEE33 joint certificate sweep (s_ready=0.9) ===")
    rows33 = sweep(f33, s33, pe33, [30, 40, 45, 50, 55, 60], 0.9)
    print("=== IEEE33 mechanism ablation @Trec=30 ===")
    abl33 = ablation(f33, s33, pe33, 6, 0.9)
    abl33_note = ("Phase-isolated. Both event-only and recovery-only branch relaxation cross "
                  "lambda=1, so the mechanism is COUPLED event/recovery thermal, NOT "
                  "recovery-deliverability alone.")
    out["IEEE33"] = {"reference_plan_hash": plan_hash(pe33), "ablation_note": abl33_note,
                     "reference_plan": {k: {str(kk): vv for kk, vv in v.items()}
                                        if isinstance(v, dict) else v for k, v in pe33.items()},
                     "s_ready": 0.9, "latency_min": 10, "Gamma": 2,
                     "n_scenarios": len(all_subsets(s33, 2)),
                     "sweep": rows33, "ablation": abl33,
                     "fixed_plan_boundary_min": derive_boundary(rows33),
                     "grid_resolution_min": 5}

    s69 = evcs_scenario(f69)
    pe69 = reference_plan(f69, s69, 24, 0.9)
    print("=== IEEE69 joint certificate sweep (s_ready=0.9) ===")
    rows69 = sweep(f69, s69, pe69, [60, 65, 70, 75, 80, 85, 90], 0.9) if pe69 else []
    out["IEEE69"] = {"reference_plan_hash": plan_hash(pe69) if pe69 else None,
                     "s_ready": 0.9, "latency_min": 10, "Gamma": 2,
                     "n_scenarios": len(all_subsets(s69, 2)),
                     "sweep": rows69,
                     "fixed_plan_boundary_min": derive_boundary(rows69),
                     "grid_resolution_min": 5}

    gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
    out["_provenance"] = {
        "config_sha256": gen["_config_sha256"][:16],
        "planner_sha256": sha(os.path.join(ROOT, "src", "robust_planner_v3.py")),
        "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
        "generator_script": "src/run_recovery_certificate.py",
        "generator_sha256": sha(os.path.join(ROOT, "src", "run_recovery_certificate.py")),
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    out["_implementation"] = {
        "certificate_module": "src/recovery_certificate.py",
        "certificate_module_sha256": sha(os.path.join(ROOT, "src", "recovery_certificate.py")),
        "semantics": "joint fixed-plan event+recovery lambda certificate"}
    out["_scope"] = ("lambda* >= 1 <=> the fixed-plan, fixed-scenario JOINT event+recovery "
                     "recourse is feasible. Not a statement about global investment "
                     "feasibility, plan optimality, or a universal recovery threshold.")
    p = os.path.join(ROOT, "results", "current", "recovery_certificate.json")
    json.dump(out, open(p, "w"), indent=2)
    print(f"wrote {p}")
