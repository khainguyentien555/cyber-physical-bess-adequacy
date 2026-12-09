# License notice

This repository combines software, data and documentation. Each component is licensed as follows.

| Component | Paths | License |
|---|---|---|
| Source code written by the authors | all `.py` files in `workflow/`, `python/` and `tests/`; `workflow/submission_v2/model/solve_mps.m`; `.github/workflows/` | **MIT** — see [LICENSE](LICENSE) |
| Author-generated data and numerical results | `workflow/config/`, `workflow/results/`, `workflow/archive/`, `workflow/submission_v2/model/` (MPS files and reference optima), `workflow/submission_v2/spreadsheets/cyres_evcs_companion.xlsx`, `results/`, `data/published/`, `checksums/`, `environment/` | **CC BY 4.0** — see [LICENSE-CC-BY-4.0.md](LICENSE-CC-BY-4.0.md) |
| Documentation | `README.md`, `docs/`, `CHANGELOG.md`, the per-directory `README.md` files, `workflow/FREEZE.md`, `workflow/manuscript/propositions.md`, `CITATION.cff`, `citation.bib` | **CC BY 4.0** |
| Figures | `figures/manuscript_submitted/` and the image files (`.pdf`, `.png`, `.svg`) in `workflow/submission_v2/figures/` | **All rights reserved** until the associated article is published; the published figures may then be subject to the publisher's copyright and reuse terms. The code-generated figures can be regenerated from the CC BY 4.0 artifacts with the MIT-licensed scripts in `workflow/submission_v2/figures/src/`. |

## Third-party material

| Material | Origin | Terms |
|---|---|---|
| IEEE 33-bus feeder (`workflow/data/case33bw.m`) | MATPOWER case file, after M. E. Baran and F. F. Wu, IEEE Trans. Power Delivery, 4(2), 1989 | MATPOWER BSD 3-clause license; attribution to the original publication; not relicensed by the authors |
| IEEE 69-bus feeder (`workflow/data/case69.m`) | MATPOWER case file, after M. E. Baran and F. F. Wu, IEEE Trans. Power Delivery, 4(1), 1989 | MATPOWER BSD 3-clause license; attribution to the original publication; not relicensed by the authors |
| CBC 2.10.3 MILP solver | bundled inside the PuLP 3.3.2 wheel, installed from PyPI; **not** redistributed here | Eclipse Public License 2.0 (COIN-OR) |
| HiGHS (cross-solver check only) | `highspy` wheel from PyPI; **not** redistributed here | MIT |

No commercial software, solver binaries, license keys or publisher-owned files are included. The manuscript itself is not part of this repository.

## How to attribute

Cite the associated article and the package version you used (see [CITATION.cff](CITATION.cff)).
