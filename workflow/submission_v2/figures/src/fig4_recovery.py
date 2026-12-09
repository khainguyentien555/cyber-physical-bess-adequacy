"""Fig. 4. Recovery boundary. (a) fixed-portfolio certificate lambda*(T_rec) on both
feeders with the globally reoptimized feasibility of the same grid points;
(b) elasticity of the global boundary to a uniform scaling of the synthetic branch
ratings (IEEE 33); (c) installed energy required over the T_rec x s_ready plane
(IEEE 33, globally reoptimized)."""
import numpy as np, re
from matplotlib.patches import Rectangle
from figstyle import *

setup()
R = reg(); G = R["global_recovery_sweep"]
L = {fk: art(f"lambda_curve_{fk}.json") for fk in ("IEEE33", "IEEE69")}
RL = {fk: art(f"rating_law_{fk}.json")["rows"] for fk in ("IEEE33", "IEEE69")}
SC = {fk: art(f"slack_criterion_{fk}.json") for fk in ("IEEE33", "IEEE69")}
M = art("trec_ready_matrix.json")
ceil = 1 / L["IEEE33"]["s_ready"]

fig = plt.figure(figsize=(DOUBLE, 2.35))
axa = fig.add_axes([0.07, 0.2, 0.36, 0.7]); axb = fig.add_axes([0.505, 0.2, 0.2, 0.7])
axc = fig.add_axes([0.79, 0.2, 0.19, 0.7])

axa.axhspan(0, 1, color=PAPER, zorder=0)
axa.axhline(1, color=INK, lw=0.6); axa.axhline(ceil, color=MUTE, lw=0.5, ls="--")
axa.text(84, ceil + 0.02, r"ceiling $1/s_{ready}$", fontsize=5.8, color=MUTE, ha="right")
axa.text(84, 0.965, "readiness not restorable", fontsize=5.8, color=MUTE, va="top", ha="right")
for fk, col, mk in (("IEEE33", F33, "o"), ("IEEE69", F69, "s")):
    c = L[fk]["curve"]; T = np.array([r["Trec_min"] for r in c]); lam = np.array([r["worst_lambda"] for r in c])
    lin = lam < ceil - 1e-6; k = (T[lin] @ lam[lin]) / (T[lin] @ T[lin])
    tt = np.linspace(0, (ceil / k), 50)
    axa.plot(tt, k * tt, color=col, lw=0.6, alpha=0.45)
    axa.plot(T, lam, mk, color=col, mfc="white", mew=0.9, ms=3.6, label=fk.replace("IEEE", "IEEE "))
    gf = {r["Trec_min"]: r["global_planning_feasible"] for r in G[fk]["global_sweep"]}
    for t, l in zip(T, lam):
        if t in gf and gf[t]: axa.plot(t, l, mk, color=col, ms=3.6)
        elif t in gf: axa.plot(t, l - 0.075, "x", color=col, ms=3.2, mew=0.8)
    b = G[fk]["global_boundary_min"]; xc = 1 / k
    axa.annotate(f"grid minimum {b} min\ninterpolated crossing {xc:.1f} min", xy=(b, lam[list(T).index(b)]),
                 xytext=((33 if fk == "IEEE33" else 58), (0.22 if fk == "IEEE33" else 0.30)),
                 fontsize=5.6, color=col, arrowprops=dict(arrowstyle="-", lw=0.45, color=col))
axa.set_xlim(25, 85); axa.set_ylim(0, 1.2)
axa.set_xlabel(r"recovery window $T_{rec}$ (min), 5 min grid")
axa.set_ylabel(r"certificate margin $\min_\omega\lambda^*$")
axa.plot([], [], "o", color=MUTE, mfc="white", label="certificate, fixed portfolio")
axa.plot([], [], "o", color=MUTE, label="global planning feasible")
axa.plot([], [], "x", color=MUTE, label="global planning infeasible")
axa.legend(loc="upper left", ncol=1, handletextpad=0.3, fontsize=5.7, borderaxespad=0.2)
label(axa, "a", -0.13)

for fk, col, mk in (("IEEE33", F33, "o"), ("IEEE69", F69, "s")):
    rows = sorted(RL[fk].values(), key=lambda r: r["multiplier"])
    m = [r["multiplier"] for r in rows]; tc = [r["T_star_continuous_min"] for r in rows]
    axb.plot(m, tc, "-", color=col, lw=0.9)
    axb.plot(m, [r["global_boundary_min"] for r in rows], mk, color=col, ms=3.0)
    for t in SC[fk]["tests"]:
        if t["set"] == "crit":
            axb.plot(t["m"], t["global_boundary_min"], "D", mfc="none", mec=INK, ms=5.2, mew=0.6)
        else:
            axb.plot(t["m"], t["global_boundary_min"], "^", mfc="white", mec=col, ms=3.6, mew=0.8)
axb.plot([], [], "-", color=MUTE, label="continuous, whole feeder")
axb.plot([], [], "o", color=MUTE, ms=3, label="5 min grid, whole feeder")
axb.plot([], [], "D", mfc="none", mec=INK, ms=4.5, label="critical set only")
axb.plot([], [], "^", mfc="white", mec=MUTE, ms=3.6, label="remainder only")
axb.set_xlabel("branch rating multiplier $m$"); axb.set_ylabel("minimum $T_{rec}$ (min)")
axb.set_xlim(0.8, 2.05); axb.set_ylim(0, 125)
axb.legend(loc="upper right", fontsize=5.3, handletextpad=0.3, borderaxespad=0.1)
label(axb, "b", -0.36)

trs = sorted({int(re.findall(r"Trec(\d+)", k)[0]) for k in M if k.startswith("Trec")})
srs = sorted({float(re.findall(r"ready([\d.]+)", k)[0]) for k in M if k.startswith("Trec")})
Z = np.full((len(srs), len(trs)), np.nan)
for i, s in enumerate(srs):
    for j, t in enumerate(trs):
        c = M[f"Trec{t}_ready{s}"]
        if c["feasible"]: Z[i, j] = c["E"]
from matplotlib.colors import LinearSegmentedColormap
cm = LinearSegmentedColormap.from_list("e", ["#eef2f6", "#9fb8cf", BLUE])
axc.imshow(Z, cmap=cm, origin="lower", aspect="auto", vmin=0, vmax=np.nanmax(Z))
for i in range(len(srs)):
    for j in range(len(trs)):
        if np.isnan(Z[i, j]):
            axc.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fc="white", ec=RED, lw=0.6, hatch="/////"))
        else:
            axc.text(j, i, f"{Z[i, j]:.2f}", ha="center", va="center", fontsize=5.3,
                     color="white" if Z[i, j] > 0.6*np.nanmax(Z) else INK)
axc.set_xticks(range(len(trs))); axc.set_xticklabels(trs); axc.set_yticks(range(len(srs))); axc.set_yticklabels(srs)
axc.set_xlabel(r"$T_{rec}$ (min)"); axc.set_ylabel(r"$s_{ready}$")
axc.set_title(r"required $\sum_b\bar E_b$ (MWh)", fontsize=6.2, color=MUTE, loc="left")
for sp in axc.spines.values(): sp.set_visible(False)
axc.tick_params(length=0)
label(axc, "c", -0.35)
save(fig, "fig4_recovery")
