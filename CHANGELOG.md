# Changelog

All notable changes to this reproducibility package are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the package uses semantic versioning.
A change to any file in `workflow/` or `results/reference/` requires a new version, a regenerated
checksum manifest and a renewed validation.

## [1.0.0] — 2026-12-09

Initial archival release, prepared while the article is under review at IEEE Transactions on Smart Grid.

### Added
- `workflow/`: byte-identical subset (131 files) of the authors' final research snapshot of
  23–24 September 2026: source code, the 34-file regression suite, configuration, MATPOWER cases,
  the 21 canonical artifacts, exported planning MILPs, figure scripts and companion workbook.
- `results/reference/`: frozen copy of the canonical artifacts as the comparison baseline.
- `figures/manuscript_submitted/`: the five figures as submitted.
- `data/published/manuscript_anchors.csv`: 175 values and claims transcribed from the December 2026
  manuscript, with location and printed precision.
- Tooling in `python/`: checksum generation and verification, repository validation, manuscript
  quantities and anchor validation, independent-solver check (HiGHS), canonical-suite runner with
  registered handling of discrepancy D1, figure and workbook regeneration, full regeneration of all
  artifacts with structural comparison.
- `tests/`: cross-artifact consistency checks and negative controls for every validator.
- Documentation (`docs/`), MIT and CC BY 4.0 licensing, CFF and BibTeX citation metadata, GitHub
  Actions validation workflow and a manual checksum-maintenance workflow.

### Validation
- See `results/validation/RELEASE_EVIDENCE.md`. GitHub Actions run #1: 6/6 jobs passed, including the
  authors' regression suite on Windows.

### Changed after the first push (no change to code, data or results)
- `.gitattributes`: exported MPS files marked `linguist-generated` so that GitHub reports the repository
  language correctly; CI result recorded in the documentation; file inventory regenerated.
