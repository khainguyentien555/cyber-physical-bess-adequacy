# Paper-to-code map

Section, table and figure numbers refer to the manuscript as submitted to IEEE Transactions on Smart
Grid on 30 November 2026 (December 2026 revision). Paths are relative to `workflow/` unless they
start with `results/`, `python/` or `data/`. "Anchors" are rows of
[`data/published/manuscript_anchors.csv`](../data/published/manuscript_anchors.csv) (quantity keys
in `python/manuscript_quantities.py`). Every artifact listed here also passes the authors'
provenance tests `test_output_provenance` and `test_declared_generators_exist`.

## Model (Sections II–IV)

| Manuscript element | Implementation | Notes |
|---|---|---|
| Feeder data, IEEE 33 / 69 | `data/case33bw.m`, `data/case69.m`; `src/network_loader.py` | MATPOWER case files; radial, 32 / 68 in-service branches |
| Scenario: clusters, build-out, synthetic ratings (headroom 0.6), event and recovery timing | `config/config.yml` → `src/build_scenario.py` → `results/generated_scenario.json`, `src/scenario.py` | config SHA-256 `d0d753c0…` is recorded in every artifact |
| Parameter sources | `config/parameter_sources.csv`, `config/cost_model.yml` | |
| Storage power/energy, SoC recursion, latency locking, readiness, backlog, LinDistFlow with octagon limits at margin 0.99, eqs. (2)–(16) | `src/robust_planner_v3.py` (`_build`) | |
| Two-stage robust formulation (17), scenario enumeration, two-pass lexicographic solve | `src/robust_planner_v3.py` (`solve_v3`) | CBC via PuLP; pass 2 pins the first stage |
| Model size and solve time (Sec. III-D) | `submission_v2/model/export_model.py` → `*.mps`, `reference_optima.json`; `results/current/scalability.json` | anchors `NV33`, `NC33`, `NV69`, `NC69`, `SOLVE`; HiGHS cross-check: `python/cross_solver_check.py` |
| Planning vs NREL cost coefficients (Sec. III-D) | `results/current/cost_model_sourced.json` (`src/run_surfaces_resumable.py cost_model_sourced`) | anchors `PPL`…`CPL`, `CRF`, `CP`, `CE`, `first_stage_identical`, `TCP` |
| Conditional adequacy relations, propositions (Sec. IV-A) | `manuscript/propositions.md`; `tests/test_propositions.py` | |
| Joint event–recovery certificate (Sec. IV-B) | `src/recovery_certificate.py` | single implementation enforced by `test_claim_artifact_consistency` |
| Solver-pinned optimal face (Sec. IV-C) | `src/run_optimal_face_analysis.py` | |
| Independent replay and AC cross-check (Sec. IV-D) | `src/independent_replay.py` (does not import the model builder); `src/ac_powerflow.py` (backward/forward sweep); `src/ac_certify_v3.py` | |

## Results (Section V)

| Manuscript item | Artifact (`results/current/`) | Generator (`src/`) | Canonical tests | Anchors |
|---|---|---|---|---|
| Sec. V-B, Fig. 2a–b: power invariant beyond first nonzero τ; energy saturation and readiness amplification | `crossfeeder_surface.json` (copied into `registry_v4.json` → `crossfeeder_latency_readiness_surface`) | `run_surfaces_resumable.py crossfeeder_surface` | `test_gate3_readiness_ratio_range` (re-solves), `test_claim_artifact_consistency` | `P33`, `P69`, `Esat*`, `Ehi*`, `AMP*` |
| Sec. V-B, Fig. 2c: designs replayed under the true latency | `eic_supplementary.json` → `A_latency_benchmark` | `run_eic_supplementary.py` | — (anchors and cross-artifact tests) | `BE0`, `BNEED10`, `BENCH_*` |
| Table II, Fig. 3: boundary portfolio, site durations, representative branch loading | `eic_supplementary.json` → `C_boundary_branch_loading`; `boundary_cap_audit.json` | `run_eic_supplementary.py`; `run_boundary_cap_audit.py` | `test_boundary_invariants`, `test_lexicographic_optimality` | `site*.P/E/dur`, `DUR`, `BRev*`, `BRrc*` |
| Sec. V-C: no single site feasible under AC (32 and 68 buses) | `ac_single_site_audit_v2.json` | `run_ac_resumable.py ac_single_site_audit_v2` | `test_ac_single_site_audit`, `test_gate5_allbus_decisive`, `test_gate5_distributed_necessity` | `SSb*`, `SSm*`, `NB*` |
| Sec. V-D, Fig. 4a: certificate proportional to T<sub>rec</sub>; crossings 58.0 / 72.4 min; boundaries 60 / 75 min | `lambda_curve_IEEE33.json`, `lambda_curve_IEEE69.json`, `recovery_certificate.json`, `global_recovery_sweep.json` | `run_lambda_curves.py`, `run_recovery_certificate_resumable.py`, `run_global_sweep.py` | `test_recovery_certificate`, `test_generator_reproduces_artifact`, `test_boundary_invariants` | `K*`, `X*`, `INT*`, `TB*`, `TBm*` |
| Sec. V-D: caps 100 MW / 500 MWh leave the result unchanged; cap utilisation 0.351 / 0.228 | `boundary_cap_audit.json` | `run_boundary_cap_audit.py` | `test_boundary_cap_audit`, `test_pmax_emax_nonbinding` | `UP*`, `CAPsame*` |
| Fig. 4c: energy over T<sub>rec</sub> × *s*<sub>ready</sub> | `trec_ready_matrix.json` | `run_surfaces_resumable.py trec_ready_matrix` (uses `run_trec_ready_matrix.py`) | `test_trec_ready_and_event_duration` | — (figure only) |
| Sec. V-E, Fig. 4b: rating law, monotone and convex; crossings at m = 0.9 / 1.1 | `rating_law_IEEE33.json`, `rating_law_IEEE69.json` | `run_rating_law.py` | `test_rating_dependence` | `C33a/b`, `C69a/b`, `RL*` |
| Sec. V-E: critical set S(0.10); remainder scaling and 8 + 6 random draws; derating by 15 % gives 70 min | `slack_criterion_IEEE33.json`, `slack_criterion_IEEE69.json` | `run_slack_criterion.py` (stages `rank`, `test`, `random`) | `test_rating_dependence` | `CRIT*`, `NR*`, `ND*`, `OUT33`, `CRITreprod*`, `RESTunch*` |
| Sec. V-F, Fig. 5a: global mechanism ablation (first stage free) | `global_mechanism_ablation.json` | `run_global_mechanism_ablation.py` | `test_global_mechanism_ablation` | `GAfeas.*`, `GAev`, `GArc` |
| Sec. V-F, Fig. 5b: attainable ranges on the optimal face | `optimal_face_analysis.json` | `run_optimal_face_analysis.py` | `test_optimal_face` | `NDevhi`, `EDevhi`, `NSoClo`, `ESoClo`, `NErec*`, `RErec*` |
| Sec. V-G, Table III: replay of 16 families, AC on the same trajectory, V<sub>min</sub> 0.9377 vs 0.9424 p.u. | `independent_replay.json` | `run_independent_replay.py` | `test_independent_replay` | `fam.*`, `famtype.*`, `RES_x1e8`, `ACS`, `ACV`, `LINV`, `VGAP` |
| Sec. V-G: separate AC battery, 4794 points, 0 violations | `ac_certification_full.json` | `run_ac_resumable.py ac_certification_full` | `test_ac_coverage_full` | `BAT`, `BAV` |
| Economic switching latency 5–25 min (cost sensitivity) | `cost_surface_vol.json` (→ registry `cost_sensitivity_and_value_of_latency`) | `run_surfaces_resumable.py cost_surface_vol` | `test_gate9_cost_invariance` | (`TCmin`, `TCmax` computed; not printed in the December text) |
| Single truth set | `registry_v4.json` | `build_registry.py` | `test_registry_v4_single_truth`, `test_claim_artifact_consistency`, `test_retired_claims` | — |

## Figures

| Manuscript figure | Submitted file (`figures/manuscript_submitted/`) | Code-generated panels (`workflow/submission_v2/figures/`) | Script |
|---|---|---|---|
| Fig. 1 adequacy chain and timeline | `fig1_adequacy_chain_and_timeline.svg` | `fig1_framework.*` | `src/fig1_framework.py` |
| Fig. 2 latency adequacy | `fig2_latency_adequacy.svg` | `fig3_latency.*` | `src/fig3_latency.py` |
| Fig. 3 boundary portfolio and branch loading | `fig3_boundary_spatial_loading.svg` | `fig2_spatial.*` | `src/fig2_spatial.py` |
| Fig. 4 certificate, rating law, T<sub>rec</sub> × readiness | `fig4_certificate_rating_readiness.svg` | `fig4_recovery.*` | `src/fig4_recovery.py` |
| Fig. 5 recovery-limited mechanism | `fig5_recovery_mechanism.svg` | `fig5_mechanism.*` | `src/fig5_mechanism.py` |

The script numbering predates the final figure order (scripts `fig2_spatial` and `fig3_latency` are
manuscript Figs. 3 and 2). Table I of the manuscript (literature comparison) has no computational content.
