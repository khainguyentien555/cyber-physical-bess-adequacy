"""Builds the companion workbook. Inputs are read from the canonical artifacts and
written as blue input cells; every derived quantity is a live Excel formula."""
import json, os, re, yaml
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CUR = os.path.join(ROOT, "results", "current")
J = lambda n: json.load(open(os.path.join(CUR, n)))
R = J("registry_v4.json"); cfg = yaml.safe_load(open(os.path.join(ROOT, "config", "config.yml")))
cost = J("cost_model_sourced.json")["_sources"]

FONT = "Arial"; BLUE = Font(name=FONT, size=10, color="0000FF"); BLK = Font(name=FONT, size=10)
HDR = Font(name=FONT, size=10, bold=True, color="FFFFFF"); TIT = Font(name=FONT, size=12, bold=True)
HFILL = PatternFill("solid", fgColor="23507A"); YEL = PatternFill("solid", fgColor="FFFF00")
thin = Side(style="thin", color="BFBFBF"); BOX = Border(top=thin, bottom=thin, left=thin, right=thin)
wb = Workbook(); wb.remove(wb.active)

def sheet(name, title, note):
    ws = wb.create_sheet(name); ws["A1"] = title; ws["A1"].font = TIT
    ws["A2"] = note; ws["A2"].font = Font(name=FONT, size=9, italic=True, color="595959")
    return ws
def header(ws, row, cols):
    for j, c in enumerate(cols, 1):
        x = ws.cell(row=row, column=j, value=c); x.font = HDR; x.fill = HFILL
        x.alignment = Alignment(wrap_text=True, vertical="center"); x.border = BOX
def put(ws, r, c, v, fmt=None, inp=False):
    x = ws.cell(row=r, column=c, value=v); x.font = BLUE if inp else BLK; x.border = BOX
    if fmt: x.number_format = fmt
    return x
def widths(ws, w):
    for i, v in enumerate(w, 1): ws.column_dimensions[get_column_letter(i)].width = v

# README
ws = sheet("README", "Companion workbook: latency and readiness conditioned BESS adequacy",
           "Blue = input read from the canonical registry or configuration. Black = live formula. Yellow = assumption, not sourced.")
rows = [("Sheet", "Content"),
        ("Parameters", "Model parameters from config/config.yml"),
        ("CRF_Cost", "NREL-anchored annualisation of BESS power and energy cost (live CRF formula)"),
        ("Latency_Energy", "Installed P and E versus latency; conditional energy identity E >= P*tau/(eta_d*s0)"),
        ("Lambda_Curves", "Certificate lambda*(T_rec); proportionality slope, residuals, interpolated crossing"),
        ("Rating_Elasticity", "Global recovery boundary versus branch rating multiplier; arc elasticities"),
        ("Trec_Readiness", "Required installed energy over T_rec x s_ready (IEEE 33)"),
        ("Latency_Benchmark", "Plans designed for an assumed latency replayed under the true latency"),
        ("Validation", "Independent replay residuals by constraint family with PASS test"),
        ("Mechanism", "Global single-factor ablation and solver-pinned optimal-face ranges"),
        ("Economics", "Cost-conditioned switching latency and value of latency reduction"),
        ("Rating_Law", "Recovery window versus branch rating multiplier on both feeders"),
        ("Critical_Set", "Critical-set criterion: scaling tests and random remainder ratings"),
        ("Provenance", "Canonical artifact, declared generator and lineage status"),
        ("Source", "All values: results/current/*.json of repository cyres-evcs; config SHA-256 " + R["_meta"]["config_sha256"][:16])]
header(ws, 4, list(rows[0]))
for i, (a, b) in enumerate(rows[1:], 5): put(ws, i, 1, a); put(ws, i, 2, b)
widths(ws, [22, 110])

# Parameters
ws = sheet("Parameters", "Model parameters", "Read from config/config.yml; the other sheets reference these cells.")
header(ws, 4, ["Symbol", "Description", "Value", "Unit"])
P = [("dt", "time step", cfg["event"]["dt_min"], "min"), ("T_ev", "event window", cfg["event"]["n_periods"]*cfg["event"]["dt_min"], "min"),
     ("eta_c", "charge efficiency", cfg["event"]["eta_ch"], "-"), ("eta_d", "discharge efficiency", cfg["event"]["eta_dis"], "-"),
     ("s0", "initial state of charge", cfg["event"]["soc0"], "-"), ("V_min", "emergency voltage floor", cfg["electrical"]["Vmin_emergency_pu"], "p.u."),
     ("V_max", "voltage ceiling", cfg["electrical"]["Vmax_pu"], "p.u."), ("P_max", "per-site power cap", cfg["planning"]["PMAX_MW"], "MW"),
     ("E_max", "per-site energy cap", cfg["planning"]["EMAX_MWh"], "MWh"), ("margin", "AC planning margin", cfg["planning"]["ac_branch_margin"], "-"),
     ("headroom", "synthetic rating headroom (limit = base peak x (1+h))", cfg["thermal"]["headroom"], "-")]
for i, (s, d, v, u) in enumerate(P, 5):
    put(ws, i, 1, s); put(ws, i, 2, d); put(ws, i, 3, v, inp=True); put(ws, i, 4, u)
ws["C15"].fill = YEL; ws["C15"].comment = Comment("Synthetic operational limit, not a measured ampacity. See Rating_Elasticity.", "authors")
widths(ws, [12, 52, 12, 8])

# CRF_Cost
ws = sheet("CRF_Cost", "NREL-anchored annualised BESS cost", "CRF = r(1+r)^n / ((1+r)^n - 1). Discount rate and FOM midpoint are assumptions (yellow).")
header(ws, 4, ["Item", "Value", "Unit", "Source"])
items = [("Discount rate r", cost["discount_rate"], "-", "assumption, swept", True),
         ("Lifetime n", cost["lifetime_years"], "yr", cost["lifetime_source"], False),
         ("Power CAPEX", cost["bess_power_USD_per_kW"], "USD/kW", cost["source"], False),
         ("Energy CAPEX", cost["bess_energy_USD_per_kWh"], "USD/kWh", cost["source"], False),
         ("Fixed O&M", cost["fom_USD_per_kW_yr"], "USD/kW-yr", cost["fom_source"], True)]
for i, (a, v, u, s, y) in enumerate(items, 5):
    put(ws, i, 1, a); c = put(ws, i, 2, v, inp=True); put(ws, i, 3, u); put(ws, i, 4, s)
    if y: c.fill = YEL
put(ws, 11, 1, "CRF"); put(ws, 11, 2, "=B5*(1+B5)^B6/((1+B5)^B6-1)", "0.00000"); put(ws, 11, 3, "1/yr")
put(ws, 12, 1, "Annualised power cost"); put(ws, 12, 2, "=B7*1000*B11/1000+B9", "0.00"); put(ws, 12, 3, "kUSD/MW-yr")
put(ws, 13, 1, "Annualised energy cost"); put(ws, 13, 2, "=B8*1000*B11/1000", "0.00"); put(ws, 13, 3, "kUSD/MWh-yr")
put(ws, 14, 1, "Registry check: CRF"); put(ws, 14, 2, cost["CRF"], "0.00000", inp=True)
put(ws, 15, 1, "Registry check passes"); put(ws, 15, 2, '=IF(ABS(B11-B14)<0.00001,"PASS","FAIL")')
cmj = J("cost_model_sourced.json"); pcf = cmj["planning_coefficients"]
put(ws, 17, 1, "Planning coefficient, power"); put(ws, 17, 2, pcf["bess_power_kUSD_per_MW_yr"], "0.00", inp=True); put(ws, 17, 3, "kUSD/MW-yr")
put(ws, 18, 1, "Planning coefficient, energy"); put(ws, 18, 2, pcf["bess_energy_kUSD_per_MWh_yr"], "0.00", inp=True); put(ws, 18, 3, "kUSD/MWh-yr")
put(ws, 19, 1, "First stage identical (planning vs NREL/CRF)"); put(ws, 19, 2, "yes" if cmj["first_stage_identical_planning_vs_sourced"] else "NO", inp=True)
put(ws, 20, 1, "Switching latency, planning / NREL (min)"); put(ws, 20, 2, cmj["provisional"]["tau_crit_min"], inp=True); put(ws, 20, 3, cmj["sourced_NREL_CRF"]["tau_crit_min"])
put(ws, 21, 1, "Note"); put(ws, 21, 2, "The planner uses the planning coefficients; reported costs refer to them.")
widths(ws, [30, 14, 14, 90])

# Latency_Energy
ws = sheet("Latency_Energy", "Installed power and energy versus latency (s_ready = 0.2)",
           "Identity column: E >= P*tau/(eta_d*s0). Equality means the SoC constraint is active; it is NOT an independent lower bound.")
header(ws, 4, ["Feeder", "tau (min)", "P (MW)", "E (MWh)", "P*tau/(eta_d*s0)", "E / identity", "E at s_ready=0.8", "amplification E(0.8)/E(0.2)"])
r0 = 5; S = R["crossfeeder_latency_readiness_surface"]
for fk in ("IEEE33", "IEEE69"):
    lo = S[fk]["ready_0.2"]; hi = S[fk]["ready_0.8"]
    for a, b in zip(lo, hi):
        put(ws, r0, 1, fk); put(ws, r0, 2, a["lat"], inp=True); put(ws, r0, 3, a.get("P", 0), "0.000", inp=True)
        put(ws, r0, 4, a.get("E", 0), "0.000", inp=True)
        put(ws, r0, 5, f"=C{r0}*B{r0}/60/(Parameters!$C$8*Parameters!$C$9)", "0.000")
        put(ws, r0, 6, f'=IF(E{r0}>0,D{r0}/E{r0},"-")', "0.000")
        put(ws, r0, 7, b.get("E", 0), "0.000", inp=True); put(ws, r0, 8, f'=IF(D{r0}>0,G{r0}/D{r0},"-")', "0.00")
        r0 += 1
widths(ws, [9, 10, 10, 10, 18, 14, 18, 26])

# Lambda_Curves
ws = sheet("Lambda_Curves", "Fixed-portfolio certificate lambda*(T_rec), s_ready = 0.9",
           "Slope through the origin over points below the ceiling 1/s_ready; crossing = 1/slope is an interpolation, the model is resolved on a 5 min grid.")
header(ws, 4, ["Feeder", "T_rec (min)", "lambda*", "below ceiling (1/0)", "fitted k*T", "residual"])
r0 = 5; blocks = {}
for fk in ("IEEE33", "IEEE69"):
    c = J(f"lambda_curve_{fk}.json")["curve"]; s = r0
    for x in c:
        put(ws, r0, 1, fk); put(ws, r0, 2, x["Trec_min"], inp=True); put(ws, r0, 3, x["worst_lambda"], "0.000000", inp=True)
        put(ws, r0, 4, f"=IF(C{r0}<1/0.9-0.000001,1,0)"); r0 += 1
    blocks[fk] = (s, r0 - 1); r0 += 1
sr = r0 + 1; header(ws, sr, ["Feeder", "slope k (1/min)", "interpolated crossing (min)", "max |residual|", "grid minimum (min)"])
for i, fk in enumerate(("IEEE33", "IEEE69")):
    a, b = blocks[fk]; rr = sr + 1 + i
    put(ws, rr, 1, fk)
    put(ws, rr, 2, f"=SUMPRODUCT(B{a}:B{b},C{a}:C{b},D{a}:D{b})/SUMPRODUCT(B{a}:B{b},B{a}:B{b},D{a}:D{b})", "0.000000")
    put(ws, rr, 3, f"=1/B{rr}", "0.00")
    for q in range(a, b + 1):
        put(ws, q, 5, f"=$B${rr}*B{q}", "0.000000"); put(ws, q, 6, f"=IF(D{q}=1,C{q}-E{q},\"ceiling\")", "0.0E+00")
    put(ws, rr, 4, f"=SUMPRODUCT(MAX(ABS(C{a}:C{b}-E{a}:E{b})*D{a}:D{b}))", "0.0E+00")
    put(ws, rr, 5, R["recovery_boundaries"][fk]["global_min_min"], inp=True)
widths(ws, [9, 14, 24, 18, 18, 14])

# Rating_Elasticity
B = J("eic_supplementary.json")["B_rating_dependence"]
ws = sheet("Rating_Elasticity", "Global recovery boundary versus uniform branch rating multiplier (IEEE 33, s_ready = 0.9)",
           "Boundary = first feasible point of a 5 min grid; the true value lies in (boundary-5, boundary]. Arc elasticity relative to m = 1.")
header(ws, 4, ["rating multiplier m", "boundary (min)", "lower bound (min)", "arc elasticity vs m=1"])
for i, b in enumerate(B, 5):
    put(ws, i, 1, b["multiplier"], "0.00", inp=True); put(ws, i, 2, b["boundary_min"], inp=True)
    put(ws, i, 3, f"=B{i}-5"); put(ws, i, 4, f'=IF(A{i}=1,"-",((B{i}-$B$6)/$B$6)/((A{i}-$A$6)/$A$6))', "0.00")
widths(ws, [22, 16, 18, 22])

# Trec_Readiness
M = J("trec_ready_matrix.json")
ws = sheet("Trec_Readiness", "Required installed energy (MWh), IEEE 33, globally reoptimised, tau = 10 min",
           "'infeasible' = no investment plan satisfies the readiness target within that recovery window.")
trs = sorted({int(re.findall(r"Trec(\d+)", k)[0]) for k in M if k.startswith("Trec")})
srs = sorted({float(re.findall(r"ready([\d.]+)", k)[0]) for k in M if k.startswith("Trec")})
header(ws, 4, ["s_ready \\ T_rec (min)"] + [str(t) for t in trs])
for i, s in enumerate(srs, 5):
    put(ws, i, 1, s, inp=True)
    for j, t in enumerate(trs, 2):
        c = M[f"Trec{t}_ready{s}"]; put(ws, i, j, c["E"] if c["feasible"] else "infeasible", "0.000", inp=True)
widths(ws, [22] + [12]*len(trs))

# Latency_Benchmark
A = J("eic_supplementary.json")["A_latency_benchmark"]
ws = sheet("Latency_Benchmark", "Plans designed for an assumed latency, replayed with the first stage pinned under the true latency (IEEE 33, s_ready = 0.2)",
           "A planner that assumes instantaneous correction (design tau = 0) installs no storage.")
header(ws, 4, ["design tau (min)", "design E (MWh)", "true tau (min)", "replay feasible", "E required at true tau", "shortfall (MWh)"])
for i, a in enumerate(A, 5):
    put(ws, i, 1, a["design_tau_min"], inp=True); put(ws, i, 2, a["design_E"], "0.000", inp=True)
    put(ws, i, 3, a["true_tau_min"], inp=True); put(ws, i, 4, "yes" if a["replay_feasible"] else "no", inp=True)
    put(ws, i, 5, a["required_E_at_true_tau"], "0.000", inp=True); put(ws, i, 6, f"=MAX(E{i}-B{i},0)", "0.000")
widths(ws, [16, 16, 14, 16, 22, 16])

# Validation
IR = J("independent_replay.json"); rep = IR["replay"]; ac = IR["same_trajectory_ac"]
ws = sheet("Validation", "Independent replay of the IEEE 33 boundary trajectory (T_rec = 60 min, s_ready = 0.9)",
           "The verifier does not import or call the optimisation model builder. Terminal backlog is tested against the model bound 1e-4 MWh.")
header(ws, 4, ["Constraint family", "type", "max residual / violation", "tolerance", "result"])
i = 5
for k, v in rep.items():
    if k.startswith("_"): continue
    if "max_abs_equality_residual" in v: typ, val, tol = "equality", v["max_abs_equality_residual"], 1e-6
    else: typ, val, tol = "inequality", v["max_inequality_violation"], 1e-6
    put(ws, i, 1, k); put(ws, i, 2, typ); put(ws, i, 3, float(val), "0.0E+00", inp=True); put(ws, i, 4, tol, "0.0E+00", inp=True)
    put(ws, i, 5, f'=IF(C{i}<=D{i},"PASS","FAIL")'); i += 1
put(ws, i + 1, 1, "all families pass"); put(ws, i + 1, 5, f'=IF(COUNTIF(E5:E{i-1},"FAIL")=0,"PASS","FAIL")')
put(ws, i + 3, 1, "certificate min lambda*"); put(ws, i + 3, 3, IR["worst_lambda"], "0.000000", inp=True); put(ws, i + 3, 5, f'=IF(C{i+3}>=1,"PASS","FAIL")')
put(ws, i + 4, 1, "same-trajectory AC steps"); put(ws, i + 4, 3, ac["timesteps_checked"], inp=True)
put(ws, i + 5, 1, "same-trajectory AC hard violations"); put(ws, i + 5, 3, ac["hard_violations"], inp=True); put(ws, i + 5, 5, f'=IF(C{i+5}=0,"PASS","FAIL")')
put(ws, i + 6, 1, "same-trajectory AC minimum voltage (p.u.)"); put(ws, i + 6, 3, ac["worst_Vmin"], "0.0000", inp=True)
put(ws, i + 6, 5, f'=IF(C{i+6}>=Parameters!$C$10,"PASS","FAIL")')
widths(ws, [40, 12, 24, 12, 10])

# Mechanism
GA = J("global_mechanism_ablation.json")["IEEE33"]["ablation"]; OF = J("optimal_face_analysis.json")["ranges"]
ws = sheet("Mechanism", "Recovery-limited point: IEEE 33, T_rec = 30 min, s_ready = 0.9", "Upper block: first stage free. Lower block: fixed portfolio, ranges over the solver-pinned optimal face.")
header(ws, 4, ["Single-factor relaxation", "global feasible", "cost (kUSD/yr)"])
for i, (k, v) in enumerate(GA.items(), 5):
    put(ws, i, 1, k); put(ws, i, 2, "yes" if v["global_planning_feasible"] else "no", inp=True)
    put(ws, i, 3, v.get("cost"), "0.00", inp=True)
r0 = 5 + len(GA) + 2
header(ws, r0, ["Case", "metric", "min (MWh)", "max (MWh)", "width"])
for ck in ("normal", "event_x10", "recovery_x10"):
    for m in ("Dev", "SoC", "Erec"):
        r0 += 1; lo, hi = [float(x) for x in OF[ck][m + "_exact"]]
        put(ws, r0, 1, ck); put(ws, r0, 2, m); put(ws, r0, 3, lo, "0.00000", inp=True); put(ws, r0, 4, hi, "0.00000", inp=True)
        put(ws, r0, 5, f"=D{r0}-C{r0}", "0.00000")
widths(ws, [30, 16, 16, 16, 12])

# Economics
cs = R["cost_sensitivity_and_value_of_latency"]
ws = sheet("Economics", "Cost-conditioned switching latency and value of latency reduction (IEEE 33)",
           "tau_crit is an economic portfolio switching point, not a physical constant; installed power is cost invariant.")
header(ws, 4, ["Cost case", "tau_crit (min)"])
for i, (k, v) in enumerate(cs["cost_sensitivity"].items(), 5): put(ws, i, 1, k); put(ws, i, 2, v["tau_crit_min"], inp=True)
put(ws, 11, 1, "range of tau_crit (min)"); put(ws, 11, 2, "=MAX(B5:B10)-MIN(B5:B10)")
header(ws, 13, ["from (min)", "to (min)", "value (kUSD/yr per min)"])
for i, v in enumerate(cs["value_of_latency"], 14):
    put(ws, i, 1, v["from_min"], inp=True); put(ws, i, 2, v["to_min"], inp=True); put(ws, i, 3, v["kUSD_per_yr_per_min"], "0.000", inp=True)
widths(ws, [26, 16, 26])

# Rating_Law
ws = sheet("Rating_Law", "Minimum recovery window versus uniform branch rating multiplier m (s_ready = 0.9)",
           "Continuous crossing T* = (1 - a)/k from two uncensored certificate points; grid boundary = first feasible 5 min point.")
header(ws, 4, ["Feeder", "m", "grid boundary (min)", "continuous T* (min)", "slope k (1/min)", "intercept a",
               "T* in grid cell", "secant dT*/dm (min per unit m)"])
r0 = 5
for fk in ("IEEE33", "IEEE69"):
    rows = sorted(J(f"rating_law_{fk}.json")["rows"].values(), key=lambda r: r["multiplier"]); first = r0
    for r in rows:
        put(ws, r0, 1, fk); put(ws, r0, 2, r["multiplier"], "0.00", inp=True); put(ws, r0, 3, r["global_boundary_min"], inp=True)
        put(ws, r0, 4, r["T_star_continuous_min"], "0.00", inp=True); put(ws, r0, 5, r["slope_per_min"], "0.000000", inp=True)
        put(ws, r0, 6, r["intercept"], "0.0E+00", inp=True)
        put(ws, r0, 7, f'=IF(AND(D{r0}>C{r0}-5,D{r0}<=C{r0}+0.000001),"yes","NO")')
        put(ws, r0, 8, "-" if r0 == first else f"=(D{r0}-D{r0-1})/(B{r0}-B{r0-1})", "0.0")
        r0 += 1
    r0 += 1
put(ws, r0 + 1, 1, "all crossings inside grid cells"); put(ws, r0 + 1, 7, f'=IF(COUNTIF(G5:G{r0-1},"NO")=0,"PASS","FAIL")')
widths(ws, [9, 8, 18, 18, 16, 14, 14, 26])

# Critical_Set
ws = sheet("Critical_Set", "Critical-set criterion S(delta): which ratings govern the recovery window",
           "S = site-feeding branches plus branches loaded within delta of their planning limit in the exact boundary trajectory.")
header(ws, 4, ["Feeder", "set scaled", "m", "delta", "boundary (min)", "whole-feeder boundary at same m", "nominal boundary", "prediction", "result"])
r0 = 5
for fk in ("IEEE33", "IEEE69"):
    Sc = J(f"slack_criterion_{fk}.json"); wf = {r["multiplier"]: r["global_boundary_min"] for r in J(f"rating_law_{fk}.json")["rows"].values()}
    for t in Sc["tests"]:
        put(ws, r0, 1, fk); put(ws, r0, 2, t["set"]); put(ws, r0, 3, t["m"], "0.00", inp=True); put(ws, r0, 4, t["delta"], "0.00", inp=True)
        put(ws, r0, 5, t["global_boundary_min"], inp=True); put(ws, r0, 6, wf.get(t["m"], "-"), inp=True)
        put(ws, r0, 7, Sc["nominal_boundary_min"], inp=True)
        put(ws, r0, 8, f'=IF(B{r0}="crit","equals whole feeder",IF(ABS(1-C{r0})<=D{r0}+1E-9,"equals nominal","moves"))')
        put(ws, r0, 9, f'=IF(H{r0}="equals whole feeder",IF(E{r0}=F{r0},"PASS","FAIL"),IF(H{r0}="equals nominal",IF(E{r0}=G{r0},"PASS","FAIL"),IF(E{r0}<>G{r0},"PASS","FAIL")))')
        r0 += 1
    put(ws, r0, 1, fk); put(ws, r0, 2, "random remainder U(0.9,1.5)")
    put(ws, r0, 5, f"{sum(d['boundary_unchanged'] for d in Sc['random'])} of {len(Sc['random'])} draws unchanged", inp=True)
    put(ws, r0, 9, "PASS" if all(d["boundary_unchanged"] for d in Sc["random"]) else "FAIL"); r0 += 2
put(ws, r0, 1, "all criterion predictions"); put(ws, r0, 9, f'=IF(COUNTIF(I5:I{r0-1},"FAIL")=0,"PASS","FAIL")')
widths(ws, [9, 26, 8, 8, 30, 28, 16, 20, 9])

# Provenance
ws = sheet("Provenance", "Canonical artifacts used by the manuscript", "Lineage: 'clean' = generated by its declared generator after the last source change; 'restamped' = behaviour-verified.")
header(ws, 4, ["artifact", "declared generator", "lineage"])
i = 5
for fn in sorted(os.listdir(CUR)):
    if not fn.endswith(".json") or fn == "registry_v4.json": continue
    d = J(fn); p = d.get("_provenance", {}) if isinstance(d, dict) else {}
    put(ws, i, 1, fn); put(ws, i, 2, p.get("generator_script", "-"))
    put(ws, i, 3, "restamped" if "restamp_justification" in p else "clean"); i += 1
widths(ws, [36, 46, 12])

out = os.path.join(os.path.dirname(__file__), "cyres_evcs_companion.xlsx"); wb.save(out); print("saved", out)
