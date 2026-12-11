# Release notes — Initial Archival Release — v1.0.0

> Paste everything below the line into the GitHub release form (tag `v1.0.0`, target `main`). Complete
> the "Associated publication" section with the verified DOI before publishing.

---

## Initial Archival Release

This release accompanies a research article on the adequacy of distributed battery storage for EV
fast-charging feeders when a degraded charging command acts on the feeder until trusted corrective
control is restored, and the storage must then be replenished before the next event.

### Associated publication

T.-K. Nguyen, T.-N. Le, B. Papari, T.-M.-C. Le, H.-M.-V. Nguyen and V.-A. Truong, "Cyber-Physical
Resilience Planning of EV Fast Charging Feeders with Distributed BESS Adequacy under Control Latency and
Readiness Requirements," *IEEE Transactions on Smart Grid*. **[Add year, volume, pages and DOI from the
publisher record before publishing.]**

### Included artifacts

- Canonical computational workflow (Python), byte-identical to the authors' final research snapshot:
  two-stage robust planning MILP (CBC via PuLP), joint event–recovery certificate, independent replay,
  backward/forward-sweep AC power flow, 13 declared generators, the authors' 34-file regression suite,
  configuration and MATPOWER IEEE 33/69-bus cases
- The 21 canonical numerical artifacts and a frozen reference copy
- Three exported planning MILPs (MPS) with recorded optima
- Figure scripts, their outputs, the five submitted figures and the companion workbook
- 175 manuscript anchors (values and explicit claims with location and printed precision)
- Tooling: integrity, repository and provenance validation, anchor validation, independent-solver check
  (HiGHS), canonical-suite runner, figure/workbook regeneration, full regeneration with structural
  comparison; cross-artifact tests and negative controls
- SHA-256 manifest with coverage check; file inventory; GitHub Actions validation

### Reproducibility scope

- Every artifact cited in the manuscript is regenerated from source by `python python/full_regeneration.py`
  and compared with the reference set; every number printed in Sections III-D and V, Tables II and III and
  the abstract is recomputed from the artifacts and checked against the manuscript.
- Not regenerable by code: the manual composition of the submitted figures. Runtimes are hardware dependent.
- Internal level: **Level 4 — end-to-end computational reproduction within the declared scope**
  (internal framework, not an external certification). Independent third-party reproduction: not assessed.

### Validation status

See `results/validation/RELEASE_EVIDENCE.md` for the full record of the release validation.

| Check | Result |
|---|---|
| GitHub Actions remote run | run #1 on `a8712eb`: 6/6 jobs passed, including the authors' suite on Windows **[re-confirm on the tagged commit before publishing]** |

### Computational environment

Python 3.12 with NumPy, SciPy, PuLP 3.3.2 (bundled CBC 2.10.3), PyYAML, Matplotlib, openpyxl; highspy and
pytest for validation. No commercial solver, MATLAB or license is required. Exact environment:
`environment/requirements-lock.txt`.

### Known discrepancies

Ten registered items (D1–D10), none affecting a reported number; see `docs/DISCREPANCY_REGISTER.md`.

### Citation and license

Cite the article and this version (`CITATION.cff`). Code: MIT. Data, results and documentation: CC BY 4.0.
Figures: all rights reserved until publication.
