# Reproducibility guide

This guide explains how to re-execute every layer of the computational record and what each layer
does and does not establish. Commands are run from the repository root.

## 1. Environment

| Item | Release environment | Notes |
|---|---|---|
| Python | 3.12.3 (64-bit) | CI also tests 3.11 and 3.13 with version ranges |
| Packages | [`environment/requirements-lock.txt`](../environment/requirements-lock.txt) | ranges: [`requirements.txt`](../requirements.txt) |
| MILP solver | CBC 2.10.3, bundled in PuLP 3.3.2 (`pulp.PULP_CBC_CMD`) | PuLP is pinned because its wheel carries the solver binary |
| Independent MILP solver | HiGHS 1.16 (`highspy`) | used only by `python/cross_solver_check.py` |
| Hardware used | 2 vCPU, 7 GiB RAM, Linux x86_64 | no GPU, no commercial license |

The authors generated the canonical artifacts with Python 3.12.3, NumPy 2.4.4, SciPy 1.17.1 and
PuLP 3.3.2 (recorded in `registry_v4.json`, field `_meta`). The release was validated with NumPy
2.5.5 and SciPy 1.18.1; see [`environment/ENVIRONMENT.md`](../environment/ENVIRONMENT.md).

```bash
python -m venv .venv
source .venv/bin/activate                 # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r environment/requirements-lock.txt
```

## 2. Level 0 — integrity

```bash
python python/verify_checksums.py
```

Recomputes the SHA-256 of every file listed in `checksums/REFERENCE_SHA256SUMS.txt` and fails on a
modified, missing or unlisted file inside the protected scope (`workflow/`, `python/`, `tests/`,
`data/`, `environment/`, `results/reference/`, `figures/manuscript_submitted/` and the release
metadata). The manifest is in GNU coreutils format, so `sha256sum --check checksums/REFERENCE_SHA256SUMS.txt`
gives the same answer on Linux. Text files are stored with LF line endings (`.gitattributes`); a
checkout that converts them to CRLF fails this check by design.

## 3. Level 1 — manuscript and artifacts agree

```bash
python python/validate_repository.py
python python/validate_manuscript_anchors.py
python python/cross_solver_check.py
```

* `validate_repository.py` (11 checks) confirms, among other things, that `results/reference/` is a
  byte-identical mirror of `workflow/results/current/`, that each artifact declares a generator that
  exists in `workflow/` and whose SHA-256 prefix matches the recorded one, and that the 34 source
  hashes recorded in `registry_v4.json` match the code on disk.
* `validate_manuscript_anchors.py` recomputes 175 manuscript quantities from raw artifact fields with
  `python/manuscript_quantities.py` and applies the printed-precision rule (the recomputed value must
  round to the printed one; integers, bus sets and qualitative verdicts must match exactly).
* `cross_solver_check.py` re-solves the three exported pass-1 MILPs (`workflow/submission_v2/model/*.mps`)
  with HiGHS. It establishes that the recorded optimum is not specific to CBC; it does not establish
  that the first-stage solution is unique (the optimal-face analysis addresses that).

## 4. Level 2 — the authors' regression suite

```bash
python python/run_canonical_suite.py
```

Copies `workflow/` to a temporary directory and runs its 34 test files with `pytest`. The tests re-solve
the planning MILP at the boundary cases, re-run certificate sweeps, re-execute the declared generator
functions and compare their output with the frozen artifacts (tolerance 1e-4 in the authors' tests),
check the two-pass lexicographic optimum, the independent replay and AC power flow. One process test
is handled as registered discrepancy D1 (see [`DISCREPANCY_REGISTER.md`](DISCREPANCY_REGISTER.md)):
it is deselected and then executed on its own, and the runner fails unless it fails for exactly the
registered reason.

Running the suite directly is equivalent: `cd workflow && python -m pytest -q` reports
33 passed and 1 failed (D1). Do this only in a copy if you want to keep `workflow/` free of caches.

## 5. Level 2b — figures and workbook

```bash
python python/regenerate_figures.py
```

Runs the five figure scripts and the workbook builder on a copy of the workflow. Figures are written
to `results/reproduced/figures/` and checked for presence (rendered bytes depend on Matplotlib and
FreeType versions and contain timestamps). The workbook is compared cell by cell with the frozen
`cyres_evcs_companion.xlsx`. The submitted figures were composed manually from these panels; see
[`figures/README.md`](../figures/README.md).

## 6. Level 3 — full regeneration from source

```bash
python python/full_regeneration.py --list           # the 22 steps and the artifact each writes
python python/full_regeneration.py                  # everything; about 2 h on 2 cores
python python/full_regeneration.py --resume         # continue after an interruption
python python/full_regeneration.py --steps scenario,lambda_curve_IEEE33   # a subset
```

The workflow is copied to `results/reproduced/workspace/`. Each step deletes its artifact(s) and
re-creates them with the generator's own command line, in dependency order; checkpointed generators
(`src/resumable.py`, 225 s per invocation) are re-invoked until they report COMPLETE. The step list
reproduces the multiplier lists and stage sequences recorded in the reference artifacts
(`rating_law_*`, `slack_criterion_*`). `registry_v4.json` is rebuilt last.

The regenerated artifacts are then compared with `results/reference/current/` by
`python/compare_artifacts.py`: identical key structure, equal strings and booleans, numbers within
`atol = rtol = 1e-6`, provenance hashes equal; only wall-clock fields (`generated_at`, `wall_s`,
`*_solve_s`), the checkpoint invocation count and the environment record in the registry (Python, NumPy,
SciPy versions) are ignored. Two registered differences (D9: one artifact is a subset of what its
generator now writes; D10: boundary-search traces) are accepted only in the narrow form defined in
`results/reference/registered_differences.json`; `--no-registered` shows the strict comparison. Results of the release run:
[`results/validation/RELEASE_EVIDENCE.md`](../results/validation/RELEASE_EVIDENCE.md).

After a full regeneration the anchors can be evaluated on the regenerated set as well:

```bash
python python/validate_manuscript_anchors.py --artifacts results/reproduced/workspace/results/current --skip-runtime
```

## 7. Repository tests

```bash
python -m pytest -q tests
```

Runs the cross-artifact consistency checks and the negative controls: each validator is run on a
temporary copy with one deliberate corruption (changed artifact value, CRLF conversion, deleted or
unlisted file, changed anchor, flipped qualitative result, generator-hash mismatch, private path,
version mismatch, wrong MILP optimum) and must fail, while the untouched copy must pass.

## 8. What reproduction does not cover

* Bit-identical floating-point results across operating systems and CPUs are not guaranteed for a
  MILP solved by branch and cut; agreement is assessed with the tolerances above. The Windows CI job
  that runs the canonical suite is informational for this reason (see `KNOWN_LIMITATIONS.md`).
* Wall-clock times (the "within 9.9 s" statement) are hardware dependent and are checked only against
  the frozen artifact.
* The manually composed manuscript figures cannot be regenerated automatically; their data panels can.
