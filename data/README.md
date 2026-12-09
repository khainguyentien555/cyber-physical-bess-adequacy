# Data

| Path | Content |
|---|---|
| `published/manuscript_anchors.csv` | 175 values and qualitative claims transcribed from the manuscript as submitted on 30 November 2026 (December 2026 revision), with section/table location, printed precision and comparison rule. These are the **expected values** used by `python/validate_manuscript_anchors.py`; the observed values are recomputed from the artifacts by `python/manuscript_quantities.py`. Columns: `docs/DATA_DICTIONARY.md` §4. |

The study's **input data** are part of the canonical workflow and are not duplicated here:
`workflow/data/case33bw.m` and `workflow/data/case69.m` (MATPOWER case files, BSD 3-clause; see
`LICENSE_NOTICE.md`) and `workflow/config/` (configuration, cost model, parameter sources). All other
inputs are derived from these by `workflow/src/build_scenario.py`.

The transcription was made from the author copy of the manuscript; each printed string was located in
the manuscript text by its section before being recorded. Prose claims (for example "infeasible for
every positive latency tested") are recorded as verdicts (`yes`, `feasible`) with the note
"prose claim".
