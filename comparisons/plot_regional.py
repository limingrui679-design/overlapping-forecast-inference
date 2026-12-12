"""Plot training cross-regional dependence and the held-out weekly interval."""

import json
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from tools.sources import ROOT

d = json.loads((ROOT / "showcase/regional.json").read_text())
r = next(x for x in d["intervals"] if x["period"] == "2023–24" and x["window"] == 7)
fig, (heat, ax) = plt.subplots(1, 2, figsize=(10.8, 4.5), layout="constrained")
fig.patch.set_facecolor("#f3f7f6")
for panel in (heat, ax):
    panel.set_facecolor("#f3f7f6")
fig.suptitle(
    "Regional dependence and the width of a forecast comparison",
    fontsize=16,
    fontweight="bold",
)
heat.imshow(
    d["correlation"],
    norm=TwoSlopeNorm(vmin=-1, vcenter=0, vmax=1),
    cmap=LinearSegmentedColormap.from_list(
        "regional", ["#a64b2a", "#eeeee9", "#136c5e"]
    ),
)
heat.set(
    xticks=range(6), yticks=range(6), xticklabels=d["regions"], yticklabels=d["regions"]
)
heat.tick_params(labelsize=8, length=0)
for i, row in enumerate(d["correlation"]):
    for j, value in enumerate(row):
        heat.text(
            j,
            i,
            f"{value:.2f}",
            ha="center",
            va="center",
            fontsize=8,
            color="white" if value > 0.65 else "#112a2a",
        )
heat.set_title("Daily loss correlations / 2020–22", loc="left", fontsize=11)
for y, (stem, label, color) in enumerate(
    [
        ("joint", "Regional covariance", "#126d61"),
        ("diagonal", "Independent regions", "#5c6197"),
    ]
):
    lo, hi = r[stem + "_low"], r[stem + "_high"]
    ax.hlines(y, lo, hi, color=color, lw=5)
    ax.scatter([r["estimate"]], [y], color="#212d34", zorder=4)
    ax.text(r["estimate"], y + 0.11, label, ha="center", fontsize=10)
    ax.text(
        r["estimate"], y - 0.14, f"{lo:.2f} to {hi:.2f} pp", ha="center", fontsize=9
    )
ax.set(ylim=(-0.42, 1.43), yticks=[], xlabel="Loss difference (percentage points)")
ax.set_title("Held-out 7-day windows / 2023–24", loc="left", fontsize=11)
ax.grid(axis="x", alpha=0.15)
ax.spines[["right", "top", "left"]].set_visible(False)
fig.savefig(ROOT / "comparisons/regional.png", dpi=155)
