"""Exploratory analysis of snapshot coverage and distribution shift."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


DATA = Path("data/derived/model_table.parquet")
OUT = Path("reports/figures")

MARCH = "2026-03-28"
JUNE = "2026-06-15"

COLORS = ["#4477AA", "#EE9944", "#228833"]

plt.rcParams.update({
    "figure.dpi": 150,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "font.size": 10,
})


def save(fig, name):
    fig.tight_layout()
    path = OUT / name
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {path}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(DATA)

    train = df[df["snapshot"] == MARCH].copy()
    test = df[df["snapshot"] == JUNE].copy()

    seen = test["id"].isin(train["id"])
    on_time = test["late_scrape"].eq(0)

    cohorts = {
        "March": train,
        "June: seen in March": test[seen],
        "June: not seen in March": test[~seen],
    }

    # Figure 1: snapshot coverage
    fig, ax = plt.subplots(figsize=(7, 4))

    counts = [len(train), len(test)]
    bars = ax.bar(
        ["March", "June"],
        counts,
        color=COLORS[:2],
    )

    ax.bar_label(bars, fmt="%d", padding=4)
    ax.set_ylim(0, max(counts) * 1.18)
    ax.set_ylabel("Number of listings")
    ax.set_title("Modeling Snapshot Coverage")

    save(fig, "eda_coverage.png")

    # Figure 2: outcome distribution
    targets = ["gone", "dormant", "gone_or_dormant"]

    x = np.arange(len(targets))
    width = 0.35

    fig, ax = plt.subplots(figsize=(8, 4))

    for i, (name, frame) in enumerate(
        [("March", train), ("June", test)]
    ):
        rates = frame[targets].mean() * 100
        bars = ax.bar(
            x + (i - 0.5) * width,
            rates,
            width,
            label=name,
            color=COLORS[i],
        )
        ax.bar_label(bars, fmt="%.1f%%", padding=3)

    ax.set_xticks(x)
    ax.set_xticklabels(["Gone", "Dormant", "Combined"])
    ax.set_ylabel("Outcome rate (%)")
    ax.set_title("Outcome Distribution Across Snapshot Pairs")
    ax.set_ylim(0, 23)
    ax.legend()

    save(fig, "eda_targets.png")

    # Figure 3: missingness shift
    missing = pd.DataFrame({
        "March": train.isna().mean() * 100,
        "June": test.isna().mean() * 100,
    })

    missing = missing[missing.max(axis=1) > 0]
    missing = missing.loc[
        missing.max(axis=1).sort_values().index
    ]

    fig, ax = plt.subplots(figsize=(9, 6))

    missing.plot.barh(
        ax=ax,
        color=COLORS[:2],
        width=0.75,
    )

    ax.set_xlabel("Missing values (%)")
    ax.set_title("Missingness Shift Between Training and Test Data")
    ax.legend()

    save(fig, "eda_missingness.png")

    # Figure 4: feature distribution shift
    features = {
        "share_available_90d": "90-day availability share",
        "number_of_reviews": "Number of reviews",
        "days_since_last_review": "Days since last review",
        "host_n_listings": "Host listing count",
    }

    fig, axes = plt.subplots(2, 2, figsize=(11, 8))

    for ax, (column, label) in zip(
        axes.flat, features.items()
    ):
        for i, (name, frame) in enumerate(cohorts.items()):
            values = np.sort(
                frame[column].dropna().to_numpy(dtype=float)
            )

            if len(values) == 0:
                continue

            if column != "share_available_90d":
                values = np.log1p(values)

            y = np.arange(1, len(values) + 1) / len(values)

            ax.step(
                values,
                y,
                where="post",
                label=name,
                color=COLORS[i],
            )

        ax.set_title(label)
        ax.set_ylabel("Empirical cumulative probability")
        ax.set_xlabel(
            "Value" if column == "share_available_90d"
            else "log(1 + value)"
        )

    axes[0, 0].legend(fontsize=8)

    fig.suptitle(
        "Feature Distribution Shift by Snapshot Coverage",
        fontsize=13,
    )

    save(fig, "eda_feature_shift.png")

    # Figure 5: disappearance rates by cohort
    groups = {
        "All March": train,
        "All June": test,
        "June on-time": test[on_time],
        "June late": test[~on_time],
        "June seen": test[seen],
        "June unseen": test[~seen],
    }

    summary = pd.DataFrame([
        {
            "cohort": name,
            "n": len(frame),
            "gone_count": int(frame["gone"].sum()),
            "gone_rate": frame["gone"].mean(),
        }
        for name, frame in groups.items()
    ])

    fig, ax = plt.subplots(figsize=(9, 5))

    bars = ax.barh(
        summary["cohort"],
        summary["gone_rate"] * 100,
        color=COLORS[0],
    )

    ax.bar_label(bars, fmt="%.1f%%", padding=4)
    ax.set_xlim(0, summary["gone_rate"].max() * 130)
    ax.set_xlabel("Disappearance rate (%)")
    ax.set_title("Disappearance Rates by Cohort")
    ax.invert_yaxis()

    save(fig, "eda_cohorts.png")

    # Print reproducible statistics for the report.
    print("\nCohort summary:")
    print(summary.to_string(index=False))

    print("\nMissingness rates (%):")
    print(missing.round(2).to_string())

    print("\nFeature medians:")
    medians = pd.DataFrame({
        name: frame[list(features)].median()
        for name, frame in cohorts.items()
    })
    print(medians.round(3).to_string())

    print("\nFeature missingness by cohort (%):")
    cohort_missing = pd.DataFrame({
        name: frame[list(features)].isna().mean() * 100
        for name, frame in cohorts.items()
    })
    print(cohort_missing.round(2).to_string())

    print("\nJune coverage and scrape timing:")
    print(pd.crosstab(
        seen.rename("seen_in_march"),
        test["late_scrape"],
    ).to_string())

    print("\nEDA completed successfully.")


if __name__ == "__main__":
    main()
