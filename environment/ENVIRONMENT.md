# Computational environment

## Release validation environment (v1.0.0)

| Item | Value |
|---|---|
| Operating system | Linux x86_64 (Ubuntu 24.04 container) |
| CPU / memory | 2 vCPU / 7 GiB |
| Python | 3.12.3 |
| Packages | `requirements-lock.txt` (NumPy 2.5.5, SciPy 1.18.1, PuLP 3.3.2, PyYAML 6.0.4, Matplotlib 3.11.2, openpyxl 3.1.5, pytest 9.2.0, highspy 1.16.1) |
| MILP solver | CBC 2.10.3 (build of 15 Dec 2019), shipped as a binary inside the PuLP 3.3.2 wheel; called through `pulp.PULP_CBC_CMD(msg=0)` with default settings (no time limit, default gap) |
| Independent solver | HiGHS 1.16.1 via `highspy`, single thread, relative MIP gap 1e-9, seed 0 (cross-check only) |

## Environment recorded by the authors (artifact generation, September 2026)

From `results/reference/current/registry_v4.json` (`_meta`) and `scalability.json` (`machine`):
Python 3.12.3, NumPy 2.4.4, SciPy 1.17.1, PuLP 3.3.2 (CBC via PuLP), x86_64, "single CPU container;
times indicative only".

The difference in NumPy and SciPy minor versions is recorded as D5 in `docs/DISCREPANCY_REGISTER.md`;
no effect on any artifact was observed.

## Notes

* PuLP must stay at 3.3.2: it carries the solver binary, and its `PULP_CBC_CMD` interface is announced
  for removal in PuLP 4.0.
* CI additionally runs Python 3.11 and 3.13 with the version ranges of `requirements.txt`, and Windows
  with the lock file.
* No GPU, no commercial solver and no license file are needed. MATLAB is not needed; the optional
  `solve_mps.m` bridge was not executed by the authors.
