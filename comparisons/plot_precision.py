"""Show coverage and interval width on the same set of repeated EIA-calibrated trials."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def main():
    data = pd.read_csv("results/coverage.csv").query(
        "process=='calibrated' and days==90 and width==7"
    )
    names = {
        "iid_windows": "IID windows",
        "nonoverlap_t": "Nonoverlap t",
        "bartlett_hac": "Bartlett HAC",
        "primitive_block": "Day-level bootstrap",
        "working_ar": "Working AR",
        "known_covariance": "Known covariance",
    }
    fig, ax = plt.subplots(figsize=(7.2, 4.3), layout="constrained")
    for row in data.itertuples():
        c = "#a44b2a" if row.method == "known_covariance" else "#086b71"
        ax.errorbar(
            row.mean_width,
            100 * row.coverage,
            yerr=[
                [100 * (row.coverage - row.wilson_low)],
                [100 * (row.wilson_high - row.coverage)],
            ],
            fmt="o",
            color=c,
            capsize=3,
        )
        offsets = {
            "primitive_block": (-12, 15),
            "bartlett_hac": (-5, -18),
            "working_ar": (-20, -21),
            "known_covariance": (8, 3),
        }
        ax.annotate(
            names[row.method],
            (row.mean_width, 100 * row.coverage),
            xytext=offsets.get(row.method, (8, 2)),
            textcoords="offset points",
            fontsize=8,
        )
    ax.axhline(95, color="#6a7481", linewidth=1, linestyle="--")
    ax.set(
        xlim=(0.9, 5.3),
        ylim=(28, 100),
        xlabel="Mean 95% interval width (paired loss units)",
        ylabel="Coverage over 1,000 repetitions (%)",
        title="Seven-day averages from 90 correlated daily observations",
    )
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig("comparisons/coverage-and-width.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
