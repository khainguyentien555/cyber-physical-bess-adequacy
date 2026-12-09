"""Fig. 5. Mechanism of the recovery-limited regime (IEEE 33, T_rec = 30 min,
s_ready = 0.9). (a) global planning feasibility with the first stage free under
eight single-factor relaxations; (b) attainable ranges of three aggregate
quantities over the solver-pinned optimal face of the fixed-portfolio certificate."""
from figstyle import *

setup()
GA = art("global_mechanism_ablation.json")["IEEE33"]["ablation"]
OF = art("optimal_face_analysis.json")["ranges"]

fig = plt.figure(figsize=(DOUBLE, 2.2))
axa = fig.add_axes([0.2, 0.19, 0.24, 0.72]); axb = fig.add_axes([0.62, 0.19, 0.36, 0.72])

names = {"baseline": "baseline", "zero_backlog": "backlog dynamics removed",
         "voltage_relax_0.10pu": r"voltage band $\pm$0.10 p.u.", "substation_x10": r"substation $\times$10",
         "recovery_pch_x10": r"recovery charge power $\times$10",
         "branch_EVENT_only_x10": r"branch limits $\times$10, event",
         "branch_RECOVERY_only_x10": r"branch limits $\times$10, recovery",
         "branch_BOTH_x10": r"branch limits $\times$10, both"}
keys = list(names)[::-1]
for i, k in enumerate(keys):
    v = GA[k]; ok = v["global_planning_feasible"]; th = k.startswith("branch")
    axa.axhline(i, color=RULE, lw=0.35, zorder=0)
    axa.plot(0, i, "o", ms=5.2, color=(BLUE if ok else "white"), mec=(BLUE if ok else RED), mew=1.0)
    axa.text(0.35, i, (f"feasible, {v['cost']:.1f} k$/yr" if ok else "infeasible"), va="center",
             fontsize=5.9, color=(BLUE if ok else RED))
axa.set_yticks(range(len(keys))); axa.set_yticklabels([names[k] for k in keys], fontsize=6.1)
axa.set_xlim(-0.3, 2.6); axa.set_xticks([]); axa.spines["bottom"].set_visible(False)
axa.set_title("global planning, first stage free", loc="left", fontsize=6.4, color=MUTE)
axa.axhspan(2.5, 7.5, color=PAPER, zorder=-1); axa.axhspan(-0.5, 2.5, color="#e8eef4", zorder=-1)
label(axa, "a", -0.95)

mets = [("Dev", "event discharge"), ("SoC", r"SoC at $T_{ev}$"), ("Erec", "recovery charge")]
cases = [("normal", INK, "nominal limits"), ("event_x10", TEAL, r"event branch $\times$10"),
         ("recovery_x10", SAND, r"recovery branch $\times$10")]
for i, (m, lab) in enumerate(mets):
    y0 = (len(mets) - 1 - i) * 1.0
    for j, (ck, c, cl) in enumerate(cases):
        lo, hi = [float(x) for x in OF[ck][m + "_exact"]]
        y = y0 + 0.24 - j * 0.24
        axb.plot([lo, hi], [y, y], color=c, lw=3.0, solid_capstyle="butt", label=cl if i == 0 else None)
        axb.plot([lo, lo], [y - 0.07, y + 0.07], color=c, lw=0.8); axb.plot([hi, hi], [y - 0.07, y + 0.07], color=c, lw=0.8)
    axb.text(-0.012, y0, lab, ha="right", va="center", fontsize=6.3)
axb.set_yticks([]); axb.spines["left"].set_visible(False)
axb.set_xlabel("attainable range over the solver pinned optimal face (MWh)")
axb.set_xlim(0, 0.47); axb.set_ylim(-0.55, 2.55)
axb.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=5.8, handlelength=1.4, columnspacing=1.0)
label(axb, "b", -0.33)
save(fig, "fig5_mechanism")
