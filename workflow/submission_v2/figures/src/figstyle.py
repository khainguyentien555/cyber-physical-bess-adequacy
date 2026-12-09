"""Shared publication style (Nature-like composition, IEEE-legible sizes).
All scientific values are read from the canonical artifacts; nothing is typed."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
CUR = os.path.join(ROOT, "results", "current")
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SINGLE, DOUBLE = 3.5, 7.16          # IEEE column widths (in)

INK = "#1a1a1a"; MUTE = "#6b6b6b"; RULE = "#bdbdbd"; PAPER = "#f4f4f2"
BLUE = "#23507a"; TEAL = "#2a7f8e"; RED = "#b2182b"; SAND = "#d8b365"; GREEN = "#3b7d4f"
F33 = BLUE; F69 = RED                 # feeder identity is consistent in every figure

def reg():
    return json.load(open(os.path.join(CUR, "registry_v4.json")))

def art(name):
    return json.load(open(os.path.join(CUR, name)))

def setup():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
        "font.size": 7, "axes.titlesize": 7, "axes.labelsize": 7,
        "xtick.labelsize": 6.3, "ytick.labelsize": 6.3, "legend.fontsize": 6.2,
        "axes.linewidth": 0.55, "xtick.major.width": 0.55, "ytick.major.width": 0.55,
        "xtick.major.size": 2.4, "ytick.major.size": 2.4,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
        "legend.frameon": False, "lines.linewidth": 1.1, "lines.markersize": 3.4,
        "svg.fonttype": "none", "pdf.fonttype": 42, "mathtext.fontset": "dejavusans"})

def label(ax, s, x=-0.16, y=1.04):
    ax.text(x, y, s, transform=ax.transAxes, fontsize=8.5, fontweight="bold", va="bottom", color=INK)

def save(fig, name):
    for ext in ("svg", "png", "pdf"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=600, bbox_inches="tight",
                    facecolor="white")
    plt.close(fig)
    print("  wrote", name, "(svg, png, pdf)")
