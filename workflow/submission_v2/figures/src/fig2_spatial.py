"""Fig. 2. Spatial anatomy of the IEEE 33 boundary case: one-line layout, sited BESS
(area proportional to energy), charging clusters, and the event-stage and
recovery-stage maximum branch loading of the exact certificate trajectory
(IEEE 33, T_rec = 60 min, s_ready = 0.9, worst disturbance subset).
Loading is relative to the planning limit (margin x synthetic rating)."""
import sys, numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from figstyle import *
sys.path.insert(0, os.path.join(ROOT, "src"))
from network_loader import load_feeders
from scenario import evcs_scenario

setup()
C = art("eic_supplementary.json")["C_boundary_branch_loading"]
f33, _ = load_feeders(os.path.join(ROOT, "data"))
scen = evcs_scenario(f33)
U = C["branch_utilisation"]

# one-line layout: the child with the deepest subtree continues the trunk
adj = {i: [] for i in range(f33.n)}
for k in range(f33.nbr):
    if f33.base_closed[k]:
        a, b = int(f33.br_from[k]), int(f33.br_to[k]); adj[a].append(b); adj[b].append(a)
par = {f33.slack: None}; order = [f33.slack]
for u in order:
    for v in adj[u]:
        if v not in par: par[v] = u; order.append(v)
kids = {i: [v for v in adj[i] if par.get(v) == i] for i in range(f33.n)}
depth = {}
for u in reversed(order): depth[u] = 1 + max([depth[c] for c in kids[u]], default=0)
pos = {f33.slack: (0.0, 0.0)}; nxt = [1.0]; sgn = [1]
def place(u):
    ch = sorted(kids[u], key=lambda c: -depth[c])
    for i, c in enumerate(ch):
        x, y = pos[u]
        if i == 0: pos[c] = (x + 1, y)
        else:
            off = nxt[0] * sgn[0]; sgn[0] *= -1
            if sgn[0] == 1: nxt[0] += 1
            pos[c] = (x + 1, y + off)
        place(c)
place(f33.slack)

cmap = LinearSegmentedColormap.from_list("load", ["#dcdcdc", "#f0c987", "#d9722b", "#8c1d18"])
norm = Normalize(0.3, 1.0)
clus = {c["bus"]: j for j, c in scen["clusters"].items()}
sites = {int(b): v for b, v in C["sites"].items()}
emax = max(v["E"] for v in sites.values())

fig, axes = plt.subplots(2, 1, figsize=(DOUBLE, 3.5), gridspec_kw={"hspace": 0.18})
for ax, key, ttl, lab in ((axes[0], "event_max", "Event stage, maximum loading over 0 to 30 min", "a"),
                          (axes[1], "recovery_max", "Recovery stage, maximum loading over 30 to 90 min", "b")):
    segs, cols, lws = [], [], []
    for k, v in U.items():
        a, b = v["from"], v["to"]
        (x1, y1), (x2, y2) = pos[a], pos[b]
        pts = [(x1, y1), (x1, y2), (x2, y2)] if y1 != y2 else [(x1, y1), (x2, y2)]
        for p, q in zip(pts[:-1], pts[1:]):
            segs.append([p, q]); cols.append(cmap(norm(v[key]))); lws.append(1.0 + 3.2*max(v[key]-0.3, 0))
    ax.add_collection(LineCollection(segs, colors=cols, linewidths=lws, capstyle="round", zorder=1))
    for i, (x, y) in pos.items():
        ax.plot(x, y, "o", ms=1.9, color=INK, zorder=2)
    kmax = max(U, key=lambda k: U[k][key]); v = U[kmax]
    xm = (pos[v["from"]][0] + pos[v["to"]][0]) / 2; ym = pos[v["to"]][1]
    ax.annotate(f"representative maximum\nbranch {int(kmax)+1}, {v[key]:.3f} of limit",
                xy=(xm, ym), xytext=(13.2, max(p[1] for p in pos.values()) + 0.9), fontsize=5.8, color=INK, va="center",
                arrowprops=dict(arrowstyle="-", lw=0.5, color=INK))
    for b, s in sites.items():
        x, y = pos[b]; r = 160*s["E"]/emax
        ax.scatter(x, y, s=r, fc="white", ec=BLUE, lw=1.0, zorder=3)
        txt = f"{s['P']:.2f} MW, {s['E']:.3f} MWh"
        if y > 0:   ax.text(x, y + 0.62, txt, ha="center", va="bottom", fontsize=5.2, color=BLUE)
        elif y < 0: ax.text(x, y - 0.62, txt, ha="center", va="top", fontsize=5.2, color=BLUE)
        else:       ax.text(x + 0.5, y, txt, ha="left", va="center", fontsize=5.2, color=BLUE)
    for b in clus:
        x, y = pos[b]; ax.plot(x - 0.5, y, marker=">", ms=3.6, color=RED, zorder=4)
    x0, y0 = pos[f33.slack]
    ax.plot(x0, y0, "s", ms=5, color=INK); ax.text(x0, y0 + 0.6, "substation", fontsize=5.6, ha="center")
    ax.set_aspect("auto"); ax.axis("off"); ax.set_title(ttl, loc="left", fontsize=6.8, color=INK)
    ax.text(-0.02, 1.02, lab, transform=ax.transAxes, fontsize=8.5, fontweight="bold")
    ys = [p[1] for p in pos.values()]; ax.set_ylim(min(ys) - 2.3, max(ys) + 2.2)
    ax.set_xlim(-0.8, max(p[0] for p in pos.values()) + 4.2)
cax = fig.add_axes([0.80, 0.94, 0.16, 0.012])
cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
cb.set_label("branch loading / planning limit", fontsize=5.8); cb.ax.tick_params(labelsize=5.4, width=0.4, length=1.8)
cb.outline.set_linewidth(0.4)
fig.text(0.02, 0.945, r"$\blacktriangleright$ charging cluster    $\bigcirc$ BESS site, area $\propto\bar E_b$",
         fontsize=6.0, color=INK)
save(fig, "fig2_spatial")
