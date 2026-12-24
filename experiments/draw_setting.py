#!/usr/bin/env python3
"""Fig. 1: (a) two hosts share a pool device, (b) an unconfined recovery stops both ranks. A sketch, not to scale."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix", "font.size": 7.5, "pdf.fonttype": 42, "hatch.linewidth": 0.5})
fig, ax = plt.subplots(figsize=(3.45, 2.08)); ax.set_xlim(0, 100); ax.set_ylim(-1.6, 76); ax.axis("off"); G = "0.82"
def box(x, y, w, h, t="", fc="white", ls="-", fs=7.2, lw=0.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", fc=fc, ec="black", lw=lw, ls=ls))
    if t: ax.text(x + w/2, y + h/2, t, ha="center", va="center", fontsize=fs, linespacing=1.0)
def arrow(a, b, lw=0.8): ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", lw=lw, color="black", shrinkA=0, shrinkB=0, mutation_scale=6))
# (a)
ax.text(0, 74, "(a)", fontsize=7.5, va="center", weight="bold")
box(26.5, 41, 73, 34.5, fc="0.96"); ax.text(28.5, 72.8, "CXL pool device", fontsize=7.2, va="center", style="italic")
YA, YB = 63, 48.5
box(0.5, YA - 5, 15.5, 10, "Host A\n(sender)", fc=G); box(0.5, YB - 5, 15.5, 10, "Host B\n(receiver)")
box(28.5, YA - 5, 10.5, 10, "request\nqueue", fc=G, fs=7); box(28.5, YB - 5, 10.5, 10, "request\nqueue", fs=7)
box(45, YB - 5, 27.5, 24.5, lw=1.5); ax.text(58.75, YA + 0.6, "shared memory\ncontroller", fontsize=7, ha="center", va="center", linespacing=1.0)
box(48.2, YB - 3, 21.1, 9.4, "maintenance\nqueue", fc="0.96", fs=6.8)
box(84, YA - 5, 13.5, 10, "DRAM\nrank 0", fc=G, fs=7); box(84, YB - 5, 13.5, 10, "DRAM\nrank 1", fs=7)
for y in (YA, YB): arrow((16, y), (28.5, y)); arrow((39, y), (45, y))
ax.text(21.2, (YA + YB)/2, "separate\nlinks", ha="center", va="center", fontsize=7, linespacing=1.0)
mid = (YA + YB)/2; ax.plot([72.5, 79], [mid, mid], color="black", lw=2.2); ax.plot([79, 79], [YB, YA], color="black", lw=2.2)
for y in (YA, YB): arrow((79, y), (84, y), 1.4)
ax.text(85, 72.4, "shared DRAM channel", fontsize=7, ha="center", va="center"); ax.plot([79, 79], [70.4, YA + 1], color="black", lw=0.5, ls=":")
# (b)
ax.text(0, 36.5, "(b)", fontsize=7.5, va="center", weight="bold")
X0 = 24; A, Z = 53, 83
for y, t in ((27, "Host A, one row"), (17.5, "DRAM, both ranks"), (8, "Host B, own rank")):
    ax.text(0, y, t, fontsize=7, va="center"); ax.plot([X0, 99], [y - 2.8, y - 2.8], color="0.6", lw=0.5)
acts = [X0 + 1 + i*3 for i in range(5)] + [X0 + 19 + i*3 for i in range(3)]
for x in acts + [Z + 2 + i*3 for i in range(5)]: ax.add_patch(Rectangle((x, 24.2), 1.7, 5.2, fc="0.6", ec="black", lw=0.4))
ax.text(X0 + 17.4, 26.6, "...", ha="center", va="center", fontsize=8); ax.text(X0 + 1, 32.2, "threshold: 128 activations", ha="left", fontsize=7, va="center")
arrow((A - 0.9, 24.2), (A - 0.9, 20.2)); ax.text(A + 0.8, 22.7, "alert", fontsize=7, va="center", style="italic")
ax.add_patch(Rectangle((A, 14.7), Z - A, 5.4, fc="white", ec="black", lw=0.7, hatch="////"))
ax.text((A + Z)/2, 17.4, "recovery", fontsize=6.9, ha="center", va="center", bbox=dict(fc="white", ec="none", pad=0.8))
for x in (25, 32, 39, 46): ax.add_patch(Rectangle((x, 5.2), 4, 5.4, fc="white", ec="black", lw=0.6))
ax.add_patch(Rectangle((55, 5.2), Z + 3 - 55, 5.4, fc="0.3", ec="black", lw=0.6)); ax.text((58 + Z)/2, 7.8, "reads wait", color="white", fontsize=7.2, ha="center", va="center")
for x in (88.5, 94.5): ax.add_patch(Rectangle((x, 5.2), 4, 5.4, fc="white", ec="black", lw=0.6))
arrow((X0, 2.6), (99, 2.6), lw=0.6); ax.text(X0, 0.4, "time (not to scale)", fontsize=6.6, ha="left", va="center")
fig.subplots_adjust(0.005, 0.005, 0.995, 0.995); fig.savefig(Path(__file__).resolve().parent.parent / "figures/fig1.pdf")
