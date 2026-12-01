import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from tools.sources import ROOT

if __name__ == "__main__":
    t = pd.read_csv(ROOT / "results/coverage.csv")
    names = {
        "iid_windows": "Independent windows",
        "nonoverlap_t": "Disjoint windows",
        "bartlett_hac": "Bartlett HAC",
        "primitive_block": "Daily block bootstrap",
        "working_ar": "Working AR(1)",
        "known_covariance": "Known covariance",
    }
    fig, panes = plt.subplots(
        1, 2, figsize=(10.2, 4.2), layout="constrained", sharey=True
    )
    for p, n in zip(panes, [90, 365], strict=True):
        for method, label in names.items():
            s = t[
                (t.process == "calibrated") & (t.days == n) & (t.method == method)
            ].sort_values("width")
            p.plot(s.width, 100 * s.coverage, marker="o", label=label)
        p.axhline(95, ls=":", color="#626262")
        p.set(
            xticks=[1, 7, 28],
            xlabel="Window length (days)",
            title=f"{n} daily observations",
            ylim=(0, 102),
        )
        p.spines[["top", "right"]].set_visible(False)
    panes[0].set_ylabel("Intervals covering the true mean (%)")
    fig.legend(
        *panes[0].get_legend_handles_labels(),
        loc="outside lower center",
        ncols=3,
        frameon=False,
    )
    fig.savefig(ROOT / "results/coverage.png", dpi=140)
    plt.close(fig)
