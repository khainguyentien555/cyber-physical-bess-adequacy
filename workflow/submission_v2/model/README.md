# Model files

| file | content |
|---|---|
| `*.mps`, `*.lp` | pass-1 planning MILP exactly as built by `src/robust_planner_v3._build()` (first stage free) |
| `reference_optima.json` | CBC optimum, size and status for each exported case |
| `export_model.py` | regenerates the MPS/LP files and the reference optima |
| `solve_mps.m` | MATLAB bridge: `mpsread` + `intlinprog`; not executed by the authors |

Cases: IEEE 33 base (tau 10 min, s_ready 0.2, T_rec 30 min); IEEE 33 boundary (s_ready 0.9, T_rec 60 min);
IEEE 69 boundary (s_ready 0.9, T_rec 75 min). The model itself is Python/PuLP; there is no MATLAB
implementation of the planner. Pass 2 (recourse tie-break with the first stage pinned) is not
exported because it does not change the investment decision.
