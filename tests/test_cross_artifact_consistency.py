"""
Cross-artifact consistency checks that are not part of the authors' suite.

Each check relates two or more frozen artifacts produced by different
generators (or an artifact and the configuration) and verifies a relation the
manuscript relies on. None of these tests re-solves an optimisation problem;
the canonical suite and the full regeneration do that.
"""
from __future__ import annotations

import json
import math

import pytest
import yaml

from conftest import ROOT

CUR = ROOT / "results" / "reference" / "current"
J = lambda n: json.loads((CUR / n).read_text(encoding="utf-8"))  # noqa: E731
CFG = yaml.safe_load((ROOT / "workflow/config/config.yml").read_text(encoding="utf-8"))


def test_boundary_portfolio_identical_across_generators():
    """The IEEE 33 boundary portfolio (Table II) is the same in the cap audit,
    the global sweep and the EIC supplementary artifact."""
    cap = [r for r in J("boundary_cap_audit.json")["IEEE33"]["rows"]
           if r["Trec_min"] == 60 and r["caps"] == "normal"][0]
    glob = [r for r in J("global_recovery_sweep.json")["IEEE33"]["global_sweep"] if r["Trec_min"] == 60][0]
    sites = J("eic_supplementary.json")["C_boundary_branch_loading"]["sites"]
    assert cap["sites"] == glob["sites"] == sorted(int(b) for b in sites)
    assert math.isclose(sum(v["P"] for v in sites.values()), cap["P"], abs_tol=2e-4)
    assert math.isclose(sum(v["E"] for v in sites.values()), cap["E"], abs_tol=2e-4)
    assert cap["cost"] == glob["cost"]


def test_table2_duration_equals_latency_over_eta_s0():
    """Every site has E/P = tau/(eta*s0) (the per-site activity of the latency constraint)."""
    tau = 10.0
    d = tau / (CFG["event"]["eta_dis"] * CFG["event"]["soc0"])
    for b, v in J("eic_supplementary.json")["C_boundary_branch_loading"]["sites"].items():
        assert abs(60 * v["E"] / v["P"] - d) < 0.02, b   # 4-decimal artifact rounding of P and E


@pytest.mark.parametrize("fk,tb", [("IEEE33", 60), ("IEEE69", 75)])
def test_boundaries_agree_certificate_global_registry(fk, tb):
    reg = J("registry_v4.json")["recovery_boundaries"][fk]
    g = J("global_recovery_sweep.json")[fk]
    assert reg["global_min_min"] == reg["fixed_plan_min_min"] == g["global_boundary_min"] == tb
    assert g["resizing_shifts_boundary"] is False
    sweep = {r["Trec_min"]: r for r in g["global_sweep"]}
    assert sweep[tb]["global_planning_feasible"] and not sweep[tb - 5]["global_planning_feasible"]


@pytest.mark.parametrize("fk,lo,hi", [("IEEE33", 55, 60), ("IEEE69", 70, 75)])
def test_certificate_crossing_lies_in_boundary_cell(fk, lo, hi):
    curve = J(f"lambda_curve_{fk}.json")["curve"]
    pts = [(x["Trec_min"], x["worst_lambda"]) for x in curve if x["worst_lambda"] < 1 / 0.9 - 1e-6]
    k = sum(a * b for a, b in pts) / sum(a * a for a, _ in pts)
    assert lo < 1 / k <= hi
    lam = {x["Trec_min"]: x["worst_lambda"] for x in curve}
    assert lam[lo] < 1.0 <= lam[hi]


def test_replay_certificate_and_eic_share_the_boundary_trajectory():
    ir = J("independent_replay.json")
    eic = J("eic_supplementary.json")["C_boundary_branch_loading"]
    lam60 = {x["Trec_min"]: x["worst_lambda"] for x in J("lambda_curve_IEEE33.json")["curve"]}[60]
    assert ir["Trec_min"] == 60 and ir["s_ready"] == 0.9 and ir["four_way_pass"] is True
    assert ir["worst_scenario"] == eic["worst_scenario"]
    assert ir["worst_lambda"] == eic["lambda"] == lam60


def test_ac_is_stricter_than_linearised_voltage_on_boundary_trajectory():
    ir = J("independent_replay.json")
    ac, lin = ir["same_trajectory_ac"]["worst_Vmin"], ir["replay"]["voltage_bounds"]["vmin"]
    assert ac < lin                       # the linear model overestimates the minimum voltage
    assert ac >= 0.9 - 1e-9               # but the AC trajectory still respects the adopted lower limit
    assert ir["same_trajectory_ac"]["hard_violations"] == 0


def test_registry_embeds_the_frozen_artifacts():
    """registry_v4 copies (not recomputes) the replay and AC summaries it cites."""
    reg = J("registry_v4.json")
    assert reg["independent_replay"]["worst_lambda"] == J("independent_replay.json")["worst_lambda"]
    assert reg["ac_certification_full"]["_summary"] == J("ac_certification_full.json")["_summary"]
