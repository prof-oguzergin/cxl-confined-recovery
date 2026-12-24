#!/usr/bin/env python3
"""Fig. 2: what the receiver experiences while the sender's rank recovers, under the queue rules. A sketch, not to scale."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "mathtext.fontset": "stix", "font.size": 7.2, "pdf.fonttype": 42, "hatch.linewidth": 0.5})
fig, ax = plt.subplots(figsize=(3.45, 1.39)); ax.set_xlim(0, 100); ax.set_ylim(-9.5, 43.5); ax.axis("off")
R = lambda x, y, w, **k: ax.add_patch(Rectangle((x, y), w, 5.6, **{**dict(fc="white", ec="black", lw=0.6), **k}))
T = lambda x, y, t, **k: ax.text(x, y, t, **{**dict(fontsize=7, va="center", ha="left", linespacing=1.0), **k})
X, w = 27, 10.6; a = X + 4; E = a + 4*w; V = a + 0.9*w; F = 13
Y0, Y1, Y2, Y3 = 32, 16.5, 7.5, -8.5      # sender's rank, shared queue, postponed or per rank, only the sender's refresh is due
T(0, Y0 + 2.8, "Sender's rank"); T(a, Y0 + 8.8, "recovery: four RFM commands"); T(V + 0.8, Y0 - 2.1, "refresh due", fontsize=6.8, color="0.15"); T(E + 0.8, Y0 - 2.1, "recovery ends", fontsize=6.8, color="0.15")
T(0, Y1 + 9.2, "Receiver's rank if both ranks are due for a refresh:", style="italic"); T(0, Y3 + 9.6, "Receiver's rank if only the sender's is due, and precharges wait in the queue:", style="italic")
T(3, Y1 + 2.8, "shared queue"); T(3, Y2 + 2.8, "postponed or\nper rank"); T(3, Y3 + 2.8, "shared queue")
for y in (Y0, Y1, Y2, Y3): ax.plot([X, 100], [y, y], color="0.7", lw=0.5)
for i in range(4): R(a + i*w, Y0, w, hatch="////"); T(a + i*w + w/2, Y0 + 2.8, f"{i+1}", ha="center", bbox=dict(fc="white", ec="none", pad=0.6))
R(E + 0.6, Y0, F, fc="0.82"); T(E + 0.6 + F/2, Y0 + 2.8, "refresh", ha="center")
for x in (V, E): [ax.plot([x, x], z, color="0.35", lw=0.6, ls=":", zorder=0) for z in ((Y1 + 11.8, Y0), (Y2, Y1 + 7.6), (Y3, Y3 + 7.6))]
def reads(y, b, r, t="wait"):      # b: interval in which the reads wait, r: start of the refresh of the receiver's rank
    x = X + 1.0
    while x < 98:
        if not (b and x + 2.6 > b[0] and x < b[1]) and not (x + 2.6 > r and x < r + F): R(x, y, 2.6)
        x += 4.6
    if b: R(b[0], y, b[1] - b[0], fc="0.3"); T((b[0] + b[1])/2, y + 2.8, t, ha="center", color="white")
    if r < 200: R(r, y, F, fc="0.82"); T(r + F/2, y + 2.8, "refresh", ha="center")
reads(Y1, (V, E + 0.6), E + 0.6, "reads wait for refresh"); reads(Y2, None, V); reads(Y3, (V + 6.5, E + 0.6), 999, "precharge waits")
fig.subplots_adjust(0.005, 0.01, 0.995, 0.995); fig.savefig(Path(__file__).resolve().parent.parent / "figures/fig2.pdf")
