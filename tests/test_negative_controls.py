"""
Negative (and matching positive) controls for every repository validator.

Each test copies the repository into a disposable temporary directory (the
exported MPS files are omitted unless the test needs them), applies one
deliberate corruption, runs the relevant validator against the copy with
``--root`` and requires a NON-ZERO exit status. The untouched copy must pass,
so a validator that always fails is detected as well as one that always
passes. The real repository is never modified.
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ROOT

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".git", "reproduced")
IGNORE_NO_MPS = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".git", "reproduced", "*.mps")


def run(script: str, root: Path, *extra) -> int:
    return subprocess.run([sys.executable, str(root / "python" / script), "--root", str(root), *extra],
                          capture_output=True, text=True).returncode


@pytest.fixture()
def repo(tmp_path) -> Path:
    """Full copy (all checksum-covered files present)."""
    dst = tmp_path / "repo"
    shutil.copytree(ROOT, dst, ignore=IGNORE)
    return dst


@pytest.fixture()
def light(tmp_path) -> Path:
    """Copy without the large MPS files (validators other than checksums/cross-solver)."""
    dst = tmp_path / "light"
    shutil.copytree(ROOT, dst, ignore=IGNORE_NO_MPS)
    return dst


def _set_json(path: Path, keys: list, value):
    obj = json.loads(path.read_text(encoding="utf-8"))
    o = obj
    for k in keys[:-1]:
        o = o[k]
    o[keys[-1]] = value
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def _edit_csv_cell(path: Path, row: int, col: str, new: str):
    rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
    rows[row][col] = new
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader(); w.writerows(rows)


ANCHOR_REPORT = ("--report", "results/validation/tmp_anchor.json")


# ── positive controls ───────────────────────────────────────────────────────
def test_positive_controls_pass(repo):
    assert run("verify_checksums.py", repo) == 0
    assert run("validate_repository.py", repo) == 0
    assert run("validate_manuscript_anchors.py", repo, *ANCHOR_REPORT) == 0


# ── integrity (checksums) ───────────────────────────────────────────────────
def test_modified_reference_artifact_fails_checksum(repo):
    _set_json(repo / "results/reference/current/independent_replay.json", ["worst_lambda"], 1.0344)
    assert run("verify_checksums.py", repo) != 0


def test_crlf_conversion_fails_checksum(repo):
    p = repo / "workflow/src/recovery_certificate.py"
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
    assert run("verify_checksums.py", repo) != 0


def test_deleted_canonical_file_fails_checksum(repo):
    (repo / "workflow/tests/test_recovery_certificate.py").unlink()
    assert run("verify_checksums.py", repo) != 0


def test_unlisted_file_in_scope_fails_checksum(repo):
    (repo / "workflow/src/extra_module.py").write_text("x = 1\n", encoding="utf-8")
    assert run("verify_checksums.py", repo) != 0


def test_crlf_manifest_fails_checksum(repo):
    m = repo / "checksums/REFERENCE_SHA256SUMS.txt"
    m.write_bytes(m.read_bytes().replace(b"\n", b"\r\n"))
    assert run("verify_checksums.py", repo) != 0


# ── manuscript anchors ──────────────────────────────────────────────────────
def test_perturbed_artifact_fails_anchors(light):
    # Table II, bus 33 power 0.7017 MW -> 0.7031 MW no longer rounds to the printed 0.702
    p = light / "results/reference/current/eic_supplementary.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    obj["C_boundary_branch_loading"]["sites"]["32"]["P"] = 0.7031
    p.write_text(json.dumps(obj), encoding="utf-8")
    assert run("validate_manuscript_anchors.py", light, *ANCHOR_REPORT) != 0


def test_changed_expected_value_fails_anchors(light):
    p = light / "data/published/manuscript_anchors.csv"
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    i = next(i for i, r in enumerate(rows) if r["quantity_key"] == "TB33")
    _edit_csv_cell(p, i, "expected", "55")
    assert run("validate_manuscript_anchors.py", light, *ANCHOR_REPORT) != 0


def test_flipped_qualitative_claim_fails_anchors(light):
    # a remainder-only scaling that moved the boundary would falsify "leaves the horizon at 60 min"
    p = light / "results/reference/current/slack_criterion_IEEE33.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    for t in obj["tests"]:
        if t["set"] == "rest" and t["m"] == 1.1:
            t["global_boundary_min"] = 55
    p.write_text(json.dumps(obj), encoding="utf-8")
    assert run("validate_manuscript_anchors.py", light, *ANCHOR_REPORT) != 0


# ── repository structure / provenance / hygiene ─────────────────────────────
def test_reference_mirror_drift_fails_repository_validation(light):
    _set_json(light / "results/reference/current/lambda_curve_IEEE33.json", ["feeder"], "IEEE33 ")
    assert run("validate_repository.py", light) != 0


def test_generator_hash_mismatch_fails_repository_validation(light):
    for d in ("results/reference/current", "workflow/results/current"):
        _set_json(light / d / "boundary_cap_audit.json", ["_provenance", "generator_sha256"], "0000000000000000")
    assert run("validate_repository.py", light) != 0


def test_private_path_fails_repository_validation(light):
    p = light / "docs/KNOWN_LIMITATIONS.md"
    p.write_text(p.read_text(encoding="utf-8") + "\nSee C:\\Users\\someone\\Desktop\\x.txt\n", encoding="utf-8")
    assert run("validate_repository.py", light) != 0


def test_version_mismatch_fails_repository_validation(light):
    (light / "VERSION").write_text("1.0.1\n", encoding="utf-8")
    assert run("validate_repository.py", light) != 0


# ── artifact comparison ─────────────────────────────────────────────────────
def test_compare_artifacts_detects_and_ignores_correctly(tmp_path):
    sys.path.insert(0, str(ROOT / "python"))
    from compare_artifacts import compare_dirs
    ref = ROOT / "results/reference/current"
    regen = tmp_path / "regen"
    shutil.copytree(ref, regen)
    name = "lambda_curve_IEEE69.json"
    # (a) identical copy matches
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name})[name]["status"] == "MATCH"
    # (b) a new timestamp alone is ignored
    _set_json(regen / name, ["_provenance", "generated_at"], "2030-01-01T00:00:00+00:00")
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name})[name]["status"] == "MATCH"
    # (c) a 1e-4 change in a certificate value is detected
    obj = json.loads((regen / name).read_text())
    obj["curve"][0]["worst_lambda"] += 1e-4
    (regen / name).write_text(json.dumps(obj))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name})[name]["status"] == "DIFFER"
    # (d) a changed provenance hash is detected
    shutil.copy(ref / name, regen / name)
    _set_json(regen / name, ["_provenance", "planner_sha256"], "ffffffffffffffff")
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name})[name]["status"] == "DIFFER"
    # (e) a missing artifact is not a pass
    (regen / name).unlink()
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name})[name]["status"] == "NOT_REGENERATED"


# ── known discrepancy D1 guard ──────────────────────────────────────────────
def test_known_discrepancy_guard_detects_change(tmp_path):
    sys.path.insert(0, str(ROOT / "python"))
    from run_canonical_suite import check_known_discrepancy
    w = tmp_path / "workflow"
    shutil.copytree(ROOT / "workflow", w, ignore=IGNORE_NO_MPS)
    ok, _ = check_known_discrepancy(w)
    assert ok, "D1 must hold on the canonical FREEZE.md"
    fz = w / "FREEZE.md"
    fz.write_text("# PROVISIONALLY FROZEN\n", encoding="utf-8")       # D1 disappears -> must be flagged
    assert not check_known_discrepancy(w)[0]
    fz.write_text("# CLOSED\n12/12 tests pass\n", encoding="utf-8")    # extra problem -> must be flagged
    assert not check_known_discrepancy(w)[0]


# ── independent solver ──────────────────────────────────────────────────────
def test_cross_solver_detects_wrong_optimum(repo):
    pytest.importorskip("highspy")
    p = repo / "workflow/submission_v2/model/reference_optima.json"
    _set_json(p, ["ieee33_base_tau10_ready02", "objective_kUSD_per_yr"], 175.9)
    assert run("cross_solver_check.py", repo, "--report", "results/validation/tmp_cs.json") != 0


# ── registered difference D9 is applied narrowly ────────────────────────────
def test_registered_difference_is_narrow(tmp_path):
    sys.path.insert(0, str(ROOT / "python"))
    from compare_artifacts import compare_dirs
    ref = ROOT / "results/reference/current"
    reg = {k: v for k, v in json.loads((ROOT / "results/reference/registered_differences.json")
                                       .read_text()).items() if not k.startswith("_")}
    name = "global_recovery_sweep.json"
    regen = tmp_path / "regen"
    regen.mkdir()
    base = json.loads((ref / name).read_text())
    # a regenerated superset (extra earlier infeasible point, no _note) is accepted
    sup = json.loads(json.dumps(base)); sup.pop("_note")
    sup["IEEE33"]["global_sweep"].insert(0, {"Trec_min": 45, "global_planning_feasible": False})
    (regen / name).write_text(json.dumps(sup))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"].startswith("MATCH_REGISTERED")
    # without the register the same file differs
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name})[name]["status"] == "DIFFER"
    # a changed reference point is NOT accepted
    bad = json.loads(json.dumps(sup))
    next(x for x in bad["IEEE33"]["global_sweep"] if x["Trec_min"] == 60)["cost"] += 0.01
    (regen / name).write_text(json.dumps(bad))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"] == "DIFFER"
    # a missing reference point is NOT accepted
    bad = json.loads(json.dumps(sup))
    bad["IEEE69"]["global_sweep"] = [x for x in bad["IEEE69"]["global_sweep"] if x["Trec_min"] != 70]
    (regen / name).write_text(json.dumps(bad))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"] == "DIFFER"
    # a changed boundary is NOT accepted
    bad = json.loads(json.dumps(sup)); bad["IEEE33"]["global_boundary_min"] = 55
    (regen / name).write_text(json.dumps(bad))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"] == "DIFFER"


def test_registered_search_trace_rule_is_narrow(tmp_path):
    sys.path.insert(0, str(ROOT / "python"))
    from compare_artifacts import compare_dirs
    ref = ROOT / "results/reference/current"
    reg = {k: v for k, v in json.loads((ROOT / "results/reference/registered_differences.json")
                                       .read_text()).items() if not k.startswith("_")}
    name = "rating_law_IEEE33.json"
    regen = tmp_path / "regen"
    regen.mkdir()
    base = json.loads((ref / name).read_text())
    alt = json.loads(json.dumps(base))
    alt["rows"]["1.000"]["grid_tests"] = [[30, False], [55, False], [60, True], [90, True]]  # other path, consistent
    (regen / name).write_text(json.dumps(alt))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"].startswith("MATCH_REGISTERED")
    bad = json.loads(json.dumps(alt)); bad["rows"]["1.000"]["grid_tests"].append([45, True])  # inconsistent point
    (regen / name).write_text(json.dumps(bad))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"] == "DIFFER"
    bad = json.loads(json.dumps(alt)); bad["rows"]["1.000"]["global_boundary_min"] = 55     # boundary changed
    (regen / name).write_text(json.dumps(bad))
    assert compare_dirs(regen, ref, 1e-6, 1e-6, {name}, reg)[name]["status"] == "DIFFER"
