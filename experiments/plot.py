#!/usr/bin/env python3
"""Draw Figs. 3 and 4 of the letter from results/ into figures/, and Figs. 1 and 2 with their own scripts."""
import json, subprocess, sys
from pathlib import Path
from statistics import stdev
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
B, C = (json.loads((ROOT / "results" / n).read_text()) for n in ("bits.json", "curves.json"))
(ROOT / "figures").mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix", "font.size": 7.5, "axes.linewidth": 0.6, "pdf.fonttype": 42})

# --- Fig. 3: share of the receiver's reads that take longer than a given time
fig, (a, b) = plt.subplots(1, 2, figsize=(3.45, 1.52), sharey=True)


def curve(ax, name, **style):
    z = [(x/1000, 100*y) for x, y in zip(C[name]["ns"], C[name]["slower"]) if y > 1e-9]
    ax.plot([x for x, _ in z] + [z[-1][0] + 0.01], [y for _, y in z] + [1e-5], **style)


OFF, DASHED = "fig3 / unconfined / shared queue / off", (0, (3, 1.5))
rule = "table1 / rows close / {} / sender first / on".format
curve(a, OFF, color="black", ls=DASHED, lw=1.0)
curve(a, "fig3 / unconfined / shared queue / on", color="black", lw=1.4)
curve(b, "fig3 / unconfined / shared queue / on", color="0.75", lw=0.9)
curve(b, OFF, color="black", ls=DASHED, lw=0.8)         # with PRAC off, no recovery is there to be confined
curve(b, rule("shared queue"), color="black", lw=1.4)
curve(b, rule("per rank"), color="0.55", lw=1.8)
curve(b, rule("postponed"), color="0.3", ls="-.", lw=1.1)
a.axvline(1.5, color="0.75", lw=0.6, zorder=0)
for ax, t in ((a, "(a) unconfined recovery"), (b, "(b) confined recovery")):
    ax.set_yscale("log"); ax.set_ylim(1.5e-4, 200); ax.set_xlim(0, 2.7); ax.set_xticks([0, 1, 2])
    ax.set_yticks([100, 10, 1, .1, .01, .001]); ax.set_yticklabels(["100%", "10%", "1%", "0.1%", "0.01%", "0.001%"]); ax.minorticks_off()
    ax.set_title(t, fontsize=7.5, pad=3); ax.set_xlabel(r"read latency ($\mu$s)", fontsize=7.5, labelpad=2)
    ax.tick_params(labelsize=7, width=0.6, length=2.5); ax.spines[["top", "right"]].set_visible(False)
a.set_ylabel("reads slower than this", fontsize=7.5, labelpad=2)
F = dict(fontsize=7, linespacing=1.0, va="center")
a.text(0.68, 0.004, "PRAC\noff", **F); a.text(1.08, 6.5, "PRAC on", ha="center", **F); a.text(1.56, 0.0006, "1.5 $\\mu$s", color="0.4", **F)
b.text(1.0, 28, "unconfined", color="0.45", **F); b.annotate("", (1.2, 2.5), (1.3, 13), arrowprops=dict(arrowstyle="-", lw=0.5, color="0.55")); b.text(0.72, 0.09, "shared\nqueue", **F)
b.text(0.72, 0.0017, "postponed\nor per rank\nor PRAC off", **F)
fig.tight_layout(pad=0.3, w_pad=0.7); fig.savefig(ROOT / "figures/fig3.pdf")

# --- Fig. 4: error rate of the receiver on a busy host
error = lambda k: 100*sum(B[k]["errors"])/sum(B[k]["bits"])
se = lambda k: stdev([100*e/n for e, n in zip(B[k]["errors"], B[k]["bits"])])/10**.5
peak = lambda k: 100*2*sum(B[k]["sender_gbps"])/10/12.8         # share of the peak bandwidth while the sender sends a 1
BUSY, X = "table2 / busy receiver host / shared queue / ", (5, 15, 30, 40, 50, 65, 80, 95)
fig, (a, b) = plt.subplots(1, 2, figsize=(3.45, 1.55))


def line(ax, points, marker, fill, size=2.8):
    ax.errorbar([x for x, _ in points], [error(k) for _, k in points], yerr=[se(k) for _, k in points], fmt=marker + "-", ms=size, capsize=1.8, capthick=0.6,
                color="black", mfc=fill, mec="black", mew=0.8, lw=0.9, elinewidth=0.6, zorder=3)


off = [error(k) for k in B if k.startswith("fig4a") and k.endswith("/ off")] + [error(BUSY + "off")]
a.axhspan(min(off), max(off), color="0.85", lw=0, zorder=1); a.text(0, max(off) + 0.6, "PRAC off", fontsize=6.8, va="bottom", color="0.25")
line(a, [(0, "table2 / separate precharges / shared queue / on")] + [(x, f"fig4a / separate precharges, {x}% / on") for x in X], "D", "white")
line(a, [(0, BUSY + "on")] + [(x, f"fig4a / default, {x}% / on") for x in sorted((*X, 20, 25))], "o", "black")
a.text(60, 8.0, "separate precharges", fontsize=6.8, ha="center"); a.text(34, 15.5, "default controller", fontsize=6.8, va="center")
a.set_xlim(-3, 100); a.set_xticks([0, 25, 50, 75, 100]); a.set_xlabel("receiver's refresh after\nthe sender's (% of interval)", fontsize=7.2, labelpad=1.5, linespacing=0.95)
a.set_title("(a) refresh times, PRAC on", fontsize=7.5, pad=3)
slowed = [f"fig4b / default sender, {n} instructions between reads / on" for n in (50, 24, 10)] + [BUSY + "on"]
streaming = [f"fig4b / streaming, {n} instructions between reads / off" for n in (24, 16, 10)] + [f"fig4b / streaming, {n} reads in flight / off" for n in (16, 24, 32, 64)]
line(b, [(peak(k), k) for k in slowed], "o", "black", 3.0); line(b, [(peak(k), k) for k in streaming], "s", "white", 3.0)
b.text(29.5, 23.5, "streaming,\nPRAC off", fontsize=7, va="center", linespacing=1.15); b.text(22.6, 1.2, "default sender", fontsize=6.8, va="center"); b.text(10.2, 14.5, "PRAC on", fontsize=7, va="center", linespacing=0.95)
b.set_xlim(0, 50); b.set_xticks([0, 10, 20, 30, 40, 50]); b.set_xlabel("sender's bandwidth\n(% of peak)", fontsize=7.2, labelpad=1.5)
b.set_title("(b) cost to the sender", fontsize=7.5, pad=3)
for ax in (a, b):
    ax.set_ylim(-1.5, 38); ax.set_yticks([0, 10, 20, 30]); ax.set_ylabel("receiver's bit errors (%)", fontsize=7.2, labelpad=1); ax.grid(color="0.92", lw=0.4)
    ax.set_axisbelow(True); ax.tick_params(width=0.6, length=2.5, labelsize=7); ax.spines[["top", "right"]].set_visible(False)
fig.subplots_adjust(0.09, 0.26, 0.985, 0.895, wspace=0.27); fig.savefig(ROOT / "figures/fig4.pdf")

for name in ("draw_setting.py", "draw_queue.py"): subprocess.run([sys.executable, Path(__file__).with_name(name)], check=True)
