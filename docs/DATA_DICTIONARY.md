# Data dictionary

Units: MW, MVA, MWh, p.u. (voltage), min (time), kUSD/yr (annualised cost, 2024 USD). Bus and branch
indices inside artifacts are **0-based** (Python); the manuscript and the anchor table use **1-based**
bus numbers (`to_bus = index + 1`). Feeder keys are `IEEE33` and `IEEE69`.

## 1. Inputs (`workflow/`)

| File | Content |
|---|---|
| `data/case33bw.m`, `data/case69.m` | MATPOWER case files (bus, generator, branch matrices; r and x in ohm, converted to p.u. by `src/network_loader.py`). `case33bw.m` also lists 5 out-of-service tie lines (status 0), which are not part of the radial model |
| `config/config.yml` | single source of all scenario parameters: voltage bands (slack 1.05, normal 0.95, emergency 0.90 p.u.), build-out diversity 0.20, EVCS power factor 0.98, event model (5-min steps, SoC₀ 0.9, η<sub>ch</sub> = η<sub>dis</sub> = 0.95), cluster buses (IEEE 33: 18, 22, 25, 33; IEEE 69: 27, 46, 61, 65), synthetic rating headroom 0.6, substation 8 MVA, planning cost coefficients, PMAX 2.0 MW and EMAX 4.0 MWh per site, AC branch margin 0.99 |
| `config/cost_model.yml` | NREL-based sourced cost model (capital recovery factor 0.0963) |
| `config/parameter_sources.csv` | `parameter, value, unit, type, source_or_derivation` — type is `standard`, `assumption` or `derived` |
| `results/generated_scenario.json` | scenario derived from the configuration (cluster capacities, branch limits in MVA, `_config_sha256`) |

## 2. Canonical artifacts (`results/reference/current/` = `workflow/results/current/`)

Every artifact except the registry has a `_provenance` block: `config_sha256`, `planner_sha256`,
`certificate_module_sha256` or `verifier_sha256` where relevant, `generator_script`,
`generator_sha256` (16-hex-digit SHA-256 prefixes), `generated_at` (UTC); checkpointed artifacts add
`source_signature` (hashes of every module the run depended on) and `execution`
(`mode`, `tasks`, `invocations`).

| Artifact | Top-level structure | Key fields |
|---|---|---|
| `crossfeeder_surface.json` | `{IEEE33, IEEE69}` → `{ready_0.2, ready_0.5, ready_0.8}` → list over latency | `lat` (min), `P` (MW), `E` (MWh), `C` (correction contract, MW), `cost`, `sites` |
| `cost_surface_vol.json` | `cost_sensitivity`, `surface`, `value_of_latency`, `planning_coefficients` | `tau_crit_min` per cost case; `kUSD_per_yr_per_min` per latency interval |
| `cost_model_sourced.json` | `_sources`, `planning_coefficients`, `sourced_coefficients`, `provisional`, `sourced_NREL_CRF`, `sourced_cost_sensitivity`, `first_stage_identical_planning_vs_sourced` | `CRF`, `derived_power_kUSD_per_MW_yr`, `derived_energy_kUSD_per_MWh_yr`, `tau_crit_min` |
| `trec_ready_matrix.json` | `Trec{15,30,60,120}_ready{0.2,0.5,0.8,0.9}` | `feasible`, `P`, `E`, `C`, recharge power/energy, final SoC, `cost` |
| `recovery_certificate.json` | `{IEEE33, IEEE69}` | `reference_plan` and its hash, `sweep[]` (`Trec_min`, `worst_lambda`, `certificate_feasible`, `fixed_plan_recourse_feasible`, `agree`, `per_scenario`), `fixed_plan_boundary_min`, `ablation` (IEEE 33) |
| `lambda_curve_IEEE33/69.json` | `curve[]` | `Trec_min`, `worst_lambda` (certificate margin λ\*), `worst_scenario`; ceiling 1/*s*<sub>ready</sub> = 1.1111 |
| `global_recovery_sweep.json` | `{IEEE33, IEEE69}` | `global_sweep[]` (first stage free: `Trec_min`, `global_planning_feasible`, `P`, `E`, `C`, `cost`, `sites`), `global_boundary_min`, `fixed_reference_plan_boundary_min`, `resizing_shifts_boundary` |
| `boundary_cap_audit.json` | `normal_caps`, `huge_caps` (100 MW / 500 MWh), `{IEEE33, IEEE69}.rows[]` | `caps`, `feasible`, `first_stage_exact`, `normal_cap_utilisation.u_P/u_E` |
| `global_mechanism_ablation.json` | `IEEE33.ablation` | eight relaxations → `global_planning_feasible`, `status`, `cost` |
| `optimal_face_analysis.json` | `ranges.{normal, event_x10, recovery_x10}` | `Dev_exact`, `SoC_exact`, `Erec_exact` = [min, max] of aggregate event discharge, SoC at T<sub>ev</sub>, recovery charge (MWh) over the solver-pinned optimal face |
| `independent_replay.json` | `replay`, `same_trajectory_ac`, `four_way_pass` | per family `max_abs_equality_residual` or `max_inequality_violation`; `voltage_bounds.vmin` (linearised); `same_trajectory_ac.worst_Vmin`, `timesteps_checked`, `hard_violations` |
| `eic_supplementary.json` | `A_latency_benchmark[]`, `B_rating_dependence[]`, `C_boundary_branch_loading` | design vs true latency (`design_tau_min`, `true_tau_min`, `replay_feasible`, `required_E_at_true_tau`); site `P`, `E`; branch `event_max`, `recovery_max` (fraction of planning limit) |
| `ac_single_site_audit_v2.json` | `{IEEE33, IEEE69}`, `_verdict` | `n_buses_tested`, `any_single_bus_viable`, `least_violating_bus` (0-based), `least_violating_bus_margin` (per unit of rating) |
| `ac_certification_full.json` | `{IEEE33, IEEE69}` → cases, `_summary` | `total_operating_points_checked`, `total_hard_violations` |
| `rating_law_IEEE33/69.json` | `rows` keyed by multiplier (`"0.900"`) | `multiplier`, `global_boundary_min`, `grid_tests` (search trace), `lambda_points`, `censored_at_ceiling_min`, `slope_per_min`, `intercept`, `T_star_continuous_min`, `E_boundary_MWh`, `P_boundary_MW`, `wall_s` |
| `slack_criterion_IEEE33/69.json` | `loading`, `tests[]`, `random[]` | branch `event_max`/`recovery_max`, `site_feeding`; test `set` (`crit`/`rest`), `m`, `delta`, `critical_to_bus` (1-based), `global_boundary_min`; random draw `boundary_unchanged` |
| `scalability.json` | `rows[]`, `machine` | `Gamma`, `n_attacks`, `continuous_vars`, `binary_vars`, `constrs`, `pass1_solve_s`, `objective` |
| `registry_v4.json` | `_meta`, one key per artifact, `recovery_boundaries`, `findings` | `_meta.source_hashes` (34 files), package versions used by the authors |

## 3. Exported models (`workflow/submission_v2/model/`)

| File | Content |
|---|---|
| `ieee33_base_tau10_ready02.mps` | pass-1 MILP, IEEE 33, τ = 10 min, *s*<sub>ready</sub> = 0.2, T<sub>rec</sub> = 30 min |
| `ieee33_boundary_tau10_ready09_trec60.mps` | IEEE 33 at the recovery boundary (*s*<sub>ready</sub> = 0.9, T<sub>rec</sub> = 60 min) |
| `ieee69_boundary_tau10_ready09_trec75.mps` | IEEE 69 at the recovery boundary (T<sub>rec</sub> = 75 min); 26.5 MiB |
| `reference_optima.json` | CBC status, objective (kUSD/yr), numbers of variables, constraints and integer variables |
| `export_model.py`, `solve_mps.m` | exporter; MATLAB `intlinprog` bridge (not executed by the authors) |

## 4. Manuscript anchors (`data/published/manuscript_anchors.csv`)

| Column | Meaning |
|---|---|
| `anchor_id` | A001… |
| `paper_item`, `manuscript_location` | section, table or figure of the December 2026 manuscript |
| `quantity` | plain-language description |
| `quantity_key` | key computed by `python/manuscript_quantities.py` |
| `expected` | value as printed (thousands separators removed) or the printed qualitative verdict |
| `unit` | unit as printed |
| `printed_decimals` | decimals printed (rule `num`) |
| `comparison` | `num` (must round to printed), `exact`, `lt` (printed upper bound), `sci2` (two-digit scientific, Table III) |
| `notes` | e.g. "prose claim", runtime caveat |

## 5. Validation outputs (not version-controlled)

`results/validation/*.json` and `results/reproduced/` are written by the tools and are ignored by git;
the release evidence is summarised in `results/validation/RELEASE_EVIDENCE.md`.
