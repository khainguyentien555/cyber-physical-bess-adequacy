"""Fig. 1. Cyber physical adequacy chain and event/recovery timeline.
Timeline durations are read from the configuration (event window, latency) and
the canonical boundary registry, not typed."""
import yaml, os
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle
from figstyle import *

setup()
cfg = yaml.safe_load(open(os.path.join(ROOT, "config", "config.yml")))
R = reg()
dt = cfg["event"]["dt_min"]
Tev = cfg["event"]["n_periods"]*dt
tau = art("lambda_curve_IEEE33.json")["latency_min"]           # base-case latency of the boundary study
Trec = R["recovery_boundaries"]["IEEE33"]["global_min_min"]

fig = plt.figure(figsize=(DOUBLE, 3.05))
ax = fig.add_axes([0, 0.44, 1, 0.56]); ax.axis("off"); ax.set_xlim(0, 100); ax.set_ylim(0, 40)

def box(x, w, title, body, fill="white", edge=INK):
    ax.add_patch(FancyBboxPatch((x, 17), w, 17, boxstyle="round,pad=0.25,rounding_size=1.2",
                                fc=fill, ec=edge, lw=0.7))
    ax.text(x + w/2, 29.6, title, ha="center", va="center", fontsize=7.1, fontweight="bold", color=INK)
    ax.text(x + w/2, 22.2, body, ha="center", va="center", fontsize=6.1, color=MUTE, linespacing=1.35)

layers = [(1, 17.5, "Control layer", "set-points issued\nover a control chain", "white"),
          (21.5, 17.5, "Bounded deviation", r"$\Delta p_j=m_j\rho(\bar P^{cap}_j-p^{ev0}_j)$" "\n" r"$\sum_j m_j\leq\Gamma$", "white"),
          (42, 17.5, "Feeder stress", "voltage, branch thermal\nand substation limits", "white"),
          (62.5, 17.5, "Distributed BESS", r"$\bar P_b$: instantaneous support" "\n" r"$\bar E_b$: duration support", "#e8eef4"),
          (83, 16.5, "Readiness", r"$e_{b,T}\geq s_{ready}\bar E_b$" "\n at every site", "#e8eef4")]
for x, w, t, b, fc in layers:
    box(x, w, t, b, fc)
for x in (18.5, 39, 59.5, 80):
    ax.add_patch(FancyArrowPatch((x + 0.2, 25.5), (x + 2.8, 25.5), arrowstyle="-|>",
                                 mutation_scale=7, lw=0.8, color=INK))
ax.text(29.5, 36.6, r"degraded control is expressed physically as a demand deviation lasting $\tau$",
        ha="center", fontsize=6.2, style="italic", color=MUTE)
ax.add_patch(Rectangle((1, 3), 38.5, 9, fc="white", ec=MUTE, lw=0.6, ls=(0, (3, 2))))
ax.text(20.2, 9.4, "First stage, decided before the disturbance", ha="center", fontsize=6.4, fontweight="bold")
ax.text(20.2, 5.4, r"siting $y_b$, power $\bar P_b$, energy $\bar E_b$, correction contract $\bar C_j$",
        ha="center", fontsize=6.1, color=MUTE)
ax.add_patch(Rectangle((42, 3), 57, 9, fc="white", ec=MUTE, lw=0.6, ls=(0, (3, 2))))
ax.text(70.5, 9.4, r"Recourse, decided for every disturbance subset $\omega$", ha="center", fontsize=6.4, fontweight="bold")
ax.text(70.5, 5.4, "discharge, legitimate and deviation service, correction, backlog, recharge",
        ha="center", fontsize=6.1, color=MUTE)
ax.text(0.5, 38.6, "a", fontsize=8.5, fontweight="bold")

tl = fig.add_axes([0.075, 0.07, 0.9, 0.3])
T = Tev + Trec
tl.set_xlim(-2, T + 2); tl.set_ylim(-1.4, 1.55); tl.set_yticks([])
tl.spines["left"].set_visible(False)
tl.add_patch(Rectangle((0, 0.15), tau, 0.6, fc=MUTE, ec=INK, lw=0.5))
tl.text(tau/2, 0.45, r"locked, $\tau$", ha="center", va="center", fontsize=6.1, color="white")
tl.add_patch(Rectangle((tau, 0.15), Tev - tau, 0.6, fc="white", ec=INK, lw=0.5))
tl.text((tau + Tev)/2, 0.45, r"correction $\leq\bar C_j$", ha="center", va="center", fontsize=6.1)
tl.add_patch(Rectangle((Tev, 0.15), Trec, 0.6, fc="#e8eef4", ec=INK, lw=0.5))
tl.text(Tev + Trec/2, 0.45, "recovery: recharge and backlog catch up", ha="center", va="center", fontsize=6.1)
tl.plot([0, Tev], [-0.45, -0.45], color=INK, lw=1.6, solid_capstyle="butt")
tl.text(Tev/2, -0.28, r"BESS discharge only, $p^{ch}=0$", ha="center", fontsize=5.9)
tl.plot([Tev, T], [-0.95, -0.95], color=BLUE, lw=1.6, solid_capstyle="butt")
tl.text(Tev + Trec/2, -1.32, r"BESS charge only, $p^{dis}=0$; terminal test at $T$", ha="center", fontsize=5.9, color=BLUE)
for x, s in ((0, "event\nonset"), (tau, "control\nrestored"), (Tev, "event\nends"), (T, r"$T$")):
    tl.axvline(x, color=RULE, lw=0.5, ls=":")
    tl.text(x, 1.0, s, ha="center", va="bottom", fontsize=5.9, color=MUTE)
tl.set_xticks(range(0, T + 1, 10))
tl.set_xlabel("time from event onset (min), 5 min resolution")
tl.text(-0.06, 1.05, "b", transform=tl.transAxes, fontsize=8.5, fontweight="bold")
save(fig, "fig1_framework")
