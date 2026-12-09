# Frozen reference results

`current/` holds byte-identical copies of the 21 canonical artifacts in `workflow/results/current/`,
and `generated_scenario.json` the canonical scenario derived from the configuration. They are the
baseline against which every replay is compared:

* `python/validate_repository.py` (S4) checks that this mirror is identical to the canonical set;
* `python/validate_manuscript_anchors.py` recomputes the manuscript values from these files;
* `python/full_regeneration.py` regenerates the artifacts in `results/reproduced/workspace/` and
  `python/compare_artifacts.py` compares them with these files.

Replays never write here: their outputs go to `results/reproduced/` (git-ignored). The structure of each
artifact is described in `docs/DATA_DICTIONARY.md`; how each was produced in `docs/NUMERICAL_LINEAGE.md`.
