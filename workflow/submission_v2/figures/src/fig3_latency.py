"""Fig. 3. Latency separates the two adequacy dimensions, and a planner that
misestimates latency fails. (a) installed power, (b) installed energy at three
readiness levels on both feeders, (c) replay of plans designed for an assumed
latency under the true latency (first stage pinned exactly, IEEE 33)."""
import numpy as np
from matplotlib.patches import Rectangle
from figstyle import *

setup()
R = reg(); S = R["crossfeeder_latency_readiness_surface"]
A = art("eic_supplementary.json")["A_latency_benchmark"]

fig = plt.figure(figsize=(DOUBLE, 2.25))
axa = fig.add_axes([0.07, 0.2, 0.22, 0.68]); axb = fig.add_axes([0.37, 0.2, 0.3, 0.68])
axc = fig.add_axes([0.76, 0.2, 0.22, 0.68])

for fk, col, mk in (("IEEE33", F33, "o"), ("IEEE69", F69, "s")):
    rows = S[fk]["ready_0.2"]
    axa.plot([r["lat"] for r in rows], [r.get("P", 0) for r in rows], "-", marker=mk, color=col,
             mfc="white", mew=0.9, label=fk.replace("IEEE", "IEEE "))
axa.set_xlabel(r"corrective control latency $\tau$ (min)"); axa.set_ylabel(r"installed power $\sum_b\bar P_b$ (MW)")
axa.set_ylim(bottom=0); axa.legend(loc="lower right"); label(axa, "a", -0.34)

shades = {"0.2": 0.35, "0.5": 0.65, "0.8": 1.0}
for fk, col, ls, mk in (("IEEE33", F33, "-", "o"), ("IEEE69", F69, "--", "s")):
    for sr, a in shades.items():
        rows = S[fk][f"ready_{sr}"]
        axb.plot([r["lat"] for r in rows], [r.get("E", 0) for r in rows], ls, marker=mk, color=col,
                 alpha=a, mfc="white" if sr != "0.8" else col, mew=0.8)
    last = S[fk]["ready_0.8"][-1]
    axb.text(last["lat"] + 0.6, last["E"], fk.replace("IEEE", "IEEE "), color=col, fontsize=6, va="center")
axb.set_xlabel(r"corrective control latency $\tau$ (min)"); axb.set_ylabel(r"installed energy $\sum_b\bar E_b$ (MWh)")
axb.set_xlim(-1, 30); axb.set_ylim(bottom=0)
for sr, a in shades.items():
    axb.plot([], [], "-", color=INK, alpha=a, label=rf"$s_{{ready}}={sr}$")
axb.legend(loc="upper left")
sat = S["IEEE33"]["ready_0.2"]
axb.annotate("low readiness saturates", xy=(sat[-1]["lat"], sat[-1]["E"]), xytext=(15.5, 2.5),
             fontsize=5.8, color=MUTE, arrowprops=dict(arrowstyle="-", lw=0.45, color=MUTE))
label(axb, "b", -0.2)

dl = sorted({r["design_tau_min"] for r in A}); tl_ = sorted({r["true_tau_min"] for r in A})
for r in A:
    i = tl_.index(r["true_tau_min"]); j = dl.index(r["design_tau_min"])
    ok = r["replay_feasible"]
    axc.add_patch(Rectangle((i - 0.45, j - 0.45), 0.9, 0.9, fc=(BLUE if ok else "#f7e1e1"),
                            ec=(BLUE if ok else RED), lw=0.7))
    if ok: axc.text(i, j, "feasible", ha="center", va="center", fontsize=5.0, color="white")
    if not ok and r["required_E_at_true_tau"] is not None:
        axc.text(i, j, f"fails\nneeds {r['required_E_at_true_tau']:.2f}", ha="center", va="center", fontsize=4.9, color=RED)
axc.set_xticks(range(len(tl_))); axc.set_xticklabels(tl_); axc.set_yticks(range(len(dl)))
axc.set_yticklabels([f"{d} min\n{[r for r in A if r['design_tau_min']==d][0]['design_E']:.2f} MWh" for d in dl], fontsize=5.8)
axc.set_xlim(-0.6, len(tl_) - 0.4); axc.set_ylim(-0.6, len(dl) - 0.4)
axc.set_xlabel(r"true latency (min)"); axc.set_title("plan designed for (rows)", fontsize=6.2, color=MUTE, loc="left")
axc.spines["left"].set_visible(False); axc.spines["bottom"].set_visible(False)
axc.tick_params(length=0)
label(axc, "c", -0.42)
save(fig, "fig3_latency")
