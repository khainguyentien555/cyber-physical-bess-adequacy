# Numerical lineage: CLOSED

The active truth set `results/current/` contains 20 artifacts, each produced by a declared generator that
exists on disk, whose hash matches, and none of which was restamped. `registry_v4.json` is built from these
artifacts only; every entry under `findings` is computed, none is typed.

## Reproduce
    pip install -r requirements.txt
    python -m pytest -q          # discovery restricted to tests/ by pytest.ini

Long generators are checkpointed (`src/resumable.py`): rerun the same command until it prints COMPLETE.
The checkpoint signature covers the generator, its helper modules, the planner, the certificate module,
the scenario code and both configuration files; any change restarts the run.

## Closed in the final lineage round
- All seven manuscript-cited artifacts regenerated from a deleted state by checkpointed generators;
  every value reproduced exactly (4794 AC points / 0 violations; lambda* 1.034322; boundaries 60/75 min;
  single-site margins 1.171157 / 1.370056; crossfeeder surface 0/108 differences).
- `crossfeeder_surface.json` previously declared a generator that writes a different file: fixed.
- `scalability.json` carried no provenance and was silently skipped by the provenance tests: regenerated,
  and both provenance tests now reject any artifact that cannot carry provenance.
- Nine non-cited artifacts (five of which declared a generator that never produced them) retired to
  `archive/retired_noncited/` with their dependent test.
- Registry findings with hand-typed numbers removed; findings are now computed.
- Manuscript cost statement corrected: the planner uses planning coefficients (60 / 25 kUSD); NREL/CRF
  coefficients (45.84 / 23.22 kUSD) give identical first-stage decisions and the same switching latency.
- Superseded entry points raise SystemExit and remain only as libraries.

## Not numerical, and only the authors can close them
1. Complete the bracketed AI-use disclosure in the Acknowledgment truthfully.
2. Every co-author reads and approves the full text.
3. Author names, affiliations, funding.
4. Confirm the DOIs marked unverified in `submission_v2/review/LITERATURE_CRITIQUE.md` (notably Nosrati 2026).
5. Check scope overlap with the authors' concurrent IEEE TSG submissions and state the distinction in the cover letter.
6. Confirm the current TSG review model; submit `manuscript_anonymous.pdf` if double-blind.
