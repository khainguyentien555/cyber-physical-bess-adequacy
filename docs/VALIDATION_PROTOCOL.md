# Validation protocol

This protocol defines what "validated" means for a release of this repository and how a reviewer, a
replicator or the authors repeat the validation. Release v1.0.0 was validated with it; the outcome is in
[`results/validation/RELEASE_EVIDENCE.md`](../results/validation/RELEASE_EVIDENCE.md).

## 1. Principles

1. **Expected values are independent of observed values.** Expected values come from the manuscript
   (anchors) or from the frozen artifacts (reference set); observed values come from a fresh
   computation. No validator reads a value it is about to check from the same file it checks.
2. **Canonical files are never edited.** A failing check is investigated and recorded in the
   discrepancy register; the checksum manifest is regenerated only after an authorised canonical change
   or a documented packaging change (`python/generate_checksums.py`, maintenance only).
3. **Every validator has a negative control.** `tests/test_negative_controls.py` corrupts a temporary
   copy in a targeted way and requires the validator to fail; the untouched copy must pass.
4. **Validation is repeated from the distributed archive**, not from the working directory used to
   build it.

## 2. Checks and acceptance criteria

| # | Check | Tool | Acceptance |
|---|---|---|---|
| V1 | Integrity and manifest coverage | `verify_checksums.py` | every listed file present with matching SHA-256; no unlisted file in scope; LF-only manifest, byte-ordered |
| V2 | Repository structure, metadata, provenance, hygiene | `validate_repository.py` | S1–S11 pass (required files; one version string; radial network data; reference mirror identical to canonical artifacts; every artifact's generator exists and its hash matches; 34 registry source hashes match; anchor schema; workflow references; Markdown links; file sizes < 100 MiB; no private paths or credentials; replay outputs git-ignored) |
| V3 | Manuscript anchors | `validate_manuscript_anchors.py` | 175/175: `num` values round to the printed digits; `exact`, `sci2`, `lt` as defined in the script |
| V4 | Independent MILP solver | `cross_solver_check.py` | for each exported MILP: same size, status Optimal, \|z<sub>HiGHS</sub> − z<sub>CBC</sub>\| ≤ 10⁻⁶·max(1, \|z<sub>CBC</sub>\|) |
| V5 | Repository tests | `pytest tests` | all pass (cross-artifact consistency, negative controls) |
| V6 | Canonical regression suite | `run_canonical_suite.py` | 33 tests pass; the deselected test fails exactly as registered (D1) |
| V7 | Figures and workbook | `regenerate_figures.py` | five scripts write PDF, PNG and SVG; workbook cells identical after numeric normalisation |
| V8 | Full regeneration | `full_regeneration.py` | every step exits 0; `generated_scenario.json` byte-identical; every regenerated artifact MATCHES the reference (structure, strings, booleans, provenance hashes; numbers within atol = rtol = 10⁻⁶; wall-clock fields, checkpoint counts and the registry's environment record ignored), or matches under a registered difference (D9, D10) in exactly its registered form; anchors re-evaluated on the regenerated set pass (runtime anchor skipped) |
| V9 | Release archive | build script | ZIP deterministic (fixed timestamps and permissions, sorted entries, no wrapper folder); SHA-256 published next to it; V1–V7 repeated on the extracted archive |

V1–V7 run in GitHub Actions on every push and pull request (`.github/workflows/validate.yml`): Ubuntu
24.04 with Python 3.12 (locked environment) runs everything; Python 3.11 and 3.13 (version ranges) run
V1–V5; Windows with Python 3.12 runs V1–V5 and, as an informational job, V6. V8 is too long for CI and is
run before each release.

## 3. Verdicts

| Verdict | Meaning |
|---|---|
| GO | V1–V9 pass; no open discrepancy affects a reported number |
| CONDITIONAL GO | V1–V7 pass; V8 incomplete or with explained, non-substantive differences; or a non-numerical action remains for the authors |
| NO GO | any of V1–V7 fails, or V8 shows a difference in a reported number |

## 4. Independent audit

An auditor who did not build the release should, starting from the published archive only:
(1) check the archive SHA-256; (2) install `environment/requirements-lock.txt` in a clean environment;
(3) run V1–V7; (4) run V8 or a subset (`--steps`) of their choice; (5) pick ten anchors at random and
trace each by hand from the manuscript sentence to the artifact field (`docs/PAPER_TO_CODE_MAP.md`);
(6) report any difference against `docs/DISCREPANCY_REGISTER.md`.
