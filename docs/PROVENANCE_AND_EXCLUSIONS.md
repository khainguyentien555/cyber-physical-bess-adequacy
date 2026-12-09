# Provenance and exclusions

## 1. Source of truth

The authors' project folder was inventoried file by file (593 files, SHA-256 of each; the inventory is
kept privately by the authors because it lists unpublished material). It contains:

| Material | Files | Role |
|---|---|---|
| Final research snapshot `tsg/` (260 files) and the archive it was taken from (`TSG_submission_final_package.zip`, SHA-256 `b00a5344…3933f8b63`, dated 2026-09-23) | 261 | **source of truth** for code, data, configuration and numerical artifacts |
| Other files of the September 2026 submission package (September manuscript PDF/TeX, freeze and consistency notes, workbook copy, figure archive) and the archive of that package | 8 | superseded by the snapshot and the December manuscript; not redistributed |
| December 2026 manuscript (DOCX/PDF, submitted 30 November 2026) | 2 | source of the expected values in `data/published/manuscript_anchors.csv`; not redistributed |
| Final figure files (`Fig *.svg`, one PNG export, November 2026) and their PowerPoint composition file | 7 | the five SVGs are redistributed in `figures/manuscript_submitted/`; the others are not |
| Development history (intermediate snapshots and earlier submission packages in `Data Analysis/`) | 303 | superseded; not redistributed |
| Literature PDFs, cover letter | 12 | not redistributed |

Why this snapshot: it is the latest complete computational state; its freeze note states that the
numerical lineage is closed; all 21 artifacts carry the same configuration hash; every source hash
recorded in its registry matches the code; its own regression suite passes (D1 aside); and all 175
numbers and claims checked in the December 2026 manuscript agree with it. No later code exists in the
project folder — the manuscript was revised after 24 September 2026 without changing a number.

All 260 files of the snapshot were compared by SHA-256 with the copy used to build this release: they
are identical.

## 2. What `workflow/` contains

`workflow/` holds 131 of the 260 snapshot files, **byte-identical** (verified at build time and protected
by `checksums/REFERENCE_SHA256SUMS.txt`): `src/` (34), `tests/` (34), `config/` (3), `data/` (2),
`results/current/` (21) and `results/generated_scenario.json`, `submission_v2/figures/` (15 figure
files + 6 scripts), `submission_v2/model/` (3 MPS files, reference optima, exporter, MATLAB bridge,
README), `submission_v2/spreadsheets/` (workbook and builder), `manuscript/propositions.md`,
`archive/pre_v4_registries/registry_mixed_lineage.json`, `FREEZE.md`, `pytest.ini`,
`requirements.txt`, `run_manifest.json`.

Two files are present only because canonical tests require them: `manuscript/propositions.md`
(`test_docs_and_discovery`) and the superseded registry in `archive/pre_v4_registries/`
(`test_registry_v4_single_truth` asserts that it has been archived, not deleted). Neither is cited.

## 3. What was excluded, and why

| Excluded (129 files) | Reason |
|---|---|
| `README.md` of the snapshot | describes the superseded v1/v2 pipeline and numbers (`results/registry.json`, 1.341 MWh, 132 AC steps) that are no longer reported; replaced by this repository's documentation |
| `manuscript/manuscript_final.tex`, `manuscript/references.bib` | September manuscript text; the manuscript is not redistributed before publication |
| `manuscript/PROVENANCE_STATEMENT.md` | intermediate audit note describing a state ("15 restamped artifacts") that the final lineage round superseded (see `workflow/FREEZE.md`) |
| `manuscript/novelty_matrix_gate2.md`, `submission_v2/review/` | internal literature and editorial self-review |
| `submission/` (whole) and `submission_v2/manuscript/` | earlier and September manuscript packages (LaTeX, PDFs, value-filled template); the value-filling logic is re-implemented as `python/manuscript_quantities.py` |
| `submission_v2/cover_letter.md`, `submission_v2/README.md`, `submission_v2/FREEZE.md`, `submission_v2/CONSISTENCY_REPORT.md` | submission correspondence and process notes; their substance is in `docs/NUMERICAL_LINEAGE.md` |
| `submission_v2/model/*.lp` (3 files, 16 MiB) | the same three MILPs as the MPS files in a second format; `export_model.py` regenerates both |
| `archive/` except the registry above (53 files) | superseded code (v1, v2, aliases), retired and non-cited artifacts, superseded audits and exploratory scripts; none is cited, all are excluded from the canonical test discovery by `pytest.ini` |
| `results/archive/`, `results/figures/`, `results/paper_figures/`, `results/tables/`, `results/result_provenance.csv` | outputs and a provenance table of the superseded v1/v2 pipeline |
| empty directories `scripts/`, `{data,src,results}/` | artefacts of the project scaffolding |

The exclusions do not affect any canonical test: the 34 canonical tests give the same result on
`workflow/` as on the complete snapshot (33 passed, 1 failed for the registered reason D1).

## 4. Files added by this release

Everything outside `workflow/`, `results/reference/` and `figures/manuscript_submitted/` was written
for the release: tooling (`python/`), repository tests (`tests/`), anchors (`data/published/`),
documentation, licenses, citation metadata, checksums and CI. `results/reference/current/` and
`results/reference/generated_scenario.json` are byte-identical copies of the canonical artifacts; the
figures in `figures/manuscript_submitted/` are byte-identical copies of the submitted SVG files,
renamed to their manuscript figure numbers.

## 5. Privacy and hygiene

No personal paths, e-mail addresses, credentials or machine identifiers are contained in the
redistributed files (checked by `validate_repository.py`, S10). Artifacts record only the Python
version, the processor architecture and package versions.
