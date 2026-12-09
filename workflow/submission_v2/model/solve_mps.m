% solve_mps.m  Re-solve the exported planning MILPs in MATLAB.
% The research model is implemented in Python (src/robust_planner_v3.py, PuLP/CBC).
% No MATLAB implementation of the model exists; this script is a solver-neutral
% bridge that reads the exported MPS files and solves them with intlinprog so the
% optimum can be checked independently of CBC. Requires the Optimization Toolbox
% (mpsread, intlinprog). NOT executed by the authors in MATLAB; compare the result
% with reference_optima.json (objective in kUSD/yr).
cases = {'ieee33_base_tau10_ready02', ...
         'ieee33_boundary_tau10_ready09_trec60', ...
         'ieee69_boundary_tau10_ready09_trec75'};
ref = jsondecode(fileread('reference_optima.json'));
opts = optimoptions('intlinprog', 'Display', 'off', 'RelativeGapTolerance', 1e-8);
for k = 1:numel(cases)
    p = mpsread([cases{k} '.mps']);
    p.options = opts;
    [x, fval, flag] = intlinprog(p);
    r = ref.(cases{k});
    fprintf('%-40s  MATLAB %.6f  CBC %.6f  flag %d  |diff| %.2e\n', ...
            cases{k}, fval, r.objective_kUSD_per_yr, flag, abs(fval - r.objective_kUSD_per_yr));
end
