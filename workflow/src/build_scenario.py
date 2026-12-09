"""
build_scenario.py
Generate ALL scenario parameters from config/config.yml. Nothing hand-copied.
 - Derives intended P_ev0 per cluster so intended-control AC Vmin = target.
 - P_cap = P_ev0 / diversity.
 - Derives branch thermal limits from base-case peak loading + headroom.
Writes results/generated_scenario.json (consumed by scenario.py) and
config/parameter_sources.csv provenance.
"""
import yaml, json, sys, os
import numpy as np
from network_loader import load_feeders
from ac_powerflow import ac_pf


def _ac_vmin_with_ev(feeder, buses, tan_phi, pev, vslack):
    Pinj = -feeder.Pd.copy(); Qinj = -feeder.Qd.copy()
    for b, p in zip(buses, pev):
        Pinj[b] -= p; Qinj[b] -= p * tan_phi
    r = ac_pf(feeder, Pinj, Qinj, vslack=vslack)
    return r["Vmin"], r


def derive_pev0(feeder, cluster_cfg, tan_phi, target_vmin, vslack):
    buses = [feeder.id2idx[cluster_cfg[c]["mid"]] for c in cluster_cfg if c.startswith("C")]
    weights = np.array([cluster_cfg[c]["w"] for c in cluster_cfg if c.startswith("C")])
    lo, hi = 0.0, 5.0
    for _ in range(50):
        s = 0.5 * (lo + hi)
        vmin, _ = _ac_vmin_with_ev(feeder, buses, tan_phi, s * weights, vslack)
        if vmin >= target_vmin:
            lo = s
        else:
            hi = s
    pev = lo * weights
    vmin, res = _ac_vmin_with_ev(feeder, buses, tan_phi, pev, vslack)
    return pev, vmin, res


def derive_branch_limits(feeder, cluster_buses, pev, tan_phi, vslack, headroom):
    """Apparent-power branch limits = intended-peak |S_branch| * (1+headroom)."""
    Pinj = -feeder.Pd.copy(); Qinj = -feeder.Qd.copy()
    for b, p in zip(cluster_buses, pev):
        Pinj[b] -= p; Qinj[b] -= p * tan_phi
    r = ac_pf(feeder, Pinj, Qinj, vslack=vslack)
    Sbr = np.sqrt(r["br_P"]**2 + r["br_Q"]**2)
    limits = {}
    for k in range(feeder.nbr):
        if feeder.base_closed[k] and np.isfinite(Sbr[k]):
            limits[k] = round(float(Sbr[k]) * (1 + headroom), 4)
    return limits


def build(datadir, cfgpath):
    cfg = yaml.safe_load(open(cfgpath))
    f33, f69 = load_feeders(datadir)
    tan_phi = float(np.tan(np.arccos(cfg["buildout"]["pf_evcs"])))
    div = cfg["buildout"]["diversity"]
    vslack = cfg["electrical"]["Vslack_pu"]
    target = cfg["electrical"]["intended_target_Vmin"]
    headroom = cfg["thermal"]["headroom"]
    import hashlib
    canon = json.dumps(cfg, sort_keys=True, separators=(",", ":"))
    out = {"_config_sha256": hashlib.sha256(canon.encode()).hexdigest()}
    for f, key in ((f33, "IEEE33"), (f69, "IEEE69")):
        ccfg = cfg["clusters"][key]
        pev, vmin, res = derive_pev0(f, ccfg, tan_phi, target, vslack)
        cluster_names = [c for c in ccfg if c.startswith("C")]
        cluster_buses = [f.id2idx[ccfg[c]["mid"]] for c in cluster_names]
        blim = derive_branch_limits(f, cluster_buses, pev, tan_phi, vslack, headroom)
        clusters = {}
        for c, p in zip(cluster_names, pev):
            clusters[c] = {"mid": ccfg[c]["mid"], "bus": int(f.id2idx[ccfg[c]["mid"]]),
                           "P_ev0": round(float(p), 4),
                           "P_cap": round(float(p) / div, 4),
                           "tan_phi": tan_phi}
        out[key] = {"intended_vmin": round(float(vmin), 4),
                    "clusters": clusters,
                    "bess_cand": [int(f.id2idx[m]) for m in ccfg["bess_cand_mids"]],
                    "bess_cand_mids": ccfg["bess_cand_mids"],
                    "branch_limits_MVA": {str(k): v for k, v in blim.items()},
                    "Ssub_MVA": cfg["thermal"]["Ssub_MVA"]}
    resdir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "results"))
    os.makedirs(resdir, exist_ok=True)
    open(os.path.join(resdir, "generated_scenario.json"), "w").write(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else "../data"
    c = sys.argv[2] if len(sys.argv) > 2 else "../config/config.yml"
    out = build(d, c)
    for key in ("IEEE33", "IEEE69"):
        print(f"{key}: intended_vmin={out[key]['intended_vmin']}")
        for c, cl in out[key]["clusters"].items():
            print(f"  {c}(bus{cl['mid']}): P_ev0={cl['P_ev0']} P_cap={cl['P_cap']}")
        nb = len(out[key]["branch_limits_MVA"])
        print(f"  branch limits derived for {nb} branches, e.g. "
              f"min={min(out[key]['branch_limits_MVA'].values()):.3f} "
              f"max={max(out[key]['branch_limits_MVA'].values()):.3f} MVA")
    print("wrote ../results/generated_scenario.json")
