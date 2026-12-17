"""Final data validation and descriptive EDA."""

import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

DATA = Path("data/derived/model_table.parquet")
DB = Path("data/derived/airbnb.sqlite")
OUT = Path("reports/figures")

MARCH = "2026-03-28"
JUNE = "2026-06-15"
SEPT = "2026-09-19"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(DATA)

    with sqlite3.connect(DB) as con:
        listings = pd.read_sql_query(
            "SELECT snapshot, id FROM listings", con
        )

    print("=== Independent label validation ===")

    for early, late in [(MARCH, JUNE), (JUNE, SEPT)]:
        rows = df[df["snapshot"] == early]
        early_ids = listings.loc[
            listings["snapshot"] == early, "id"
        ]
        next_ids = listings.loc[
            listings["snapshot"] == late, "id"
        ]

        assert rows["id"].is_unique
        assert early_ids.is_unique
        assert set(rows["id"]) == set(early_ids)

        expected = (~rows["id"].isin(next_ids)).astype(int)
        mismatches = int((expected != rows["gone"]).sum())

        print(
            f"{early} -> {late}: "
            f"n={len(rows)}, gone={expected.sum()}, "
            f"mismatches={mismatches}"
        )

        assert mismatches == 0

    assert df["number_of_reviews"].notna().all()
    assert df["number_of_reviews"].ge(0).all()

    df["review_group"] = pd.cut(
        df["number_of_reviews"],
        bins=[-1, 0, 5, 20, 50, float("inf")],
        labels=["0", "1-5", "6-20", "21-50", "51+"]
    )

    summary = df.groupby(
        ["snapshot", "review_group"],
        observed=True
    ).agg(
        listings=("id", "size"),
        gone=("gone", "sum"),
        gone_rate=("gone", "mean")
    )

    summary["gone_rate"] *= 100

    print("\n=== Review history and disappearance ===")
    print(summary.round(2).to_string())

    rates = summary["gone_rate"].unstack("snapshot")
    rates = rates.rename(columns={
        MARCH: "March to June",
        JUNE: "June to September"
    })

    ax = rates.plot.bar(
        figsize=(9, 5),
        color=["#4477AA", "#EE9944"],
        rot=0
    )

    ax.set_xlabel("Number of historical reviews")
    ax.set_ylabel("Disappearance rate (%)")
    ax.set_title("Review History and Disappearance")
    ax.legend(title="Snapshot pair")

    for bars in ax.containers:
        ax.bar_label(bars, fmt="%.1f%%", padding=3)

    ax.set_ylim(0, 34)
    plt.tight_layout()
    plt.savefig(
        OUT / "eda_review_disappearance.png",
        dpi=150
    )
    plt.close()

    march = df[df["snapshot"] == MARCH]
    june = df[df["snapshot"] == JUNE].copy()

    june["seen_in_march"] = june["id"].isin(march["id"])

    cohorts = june.groupby(
        ["seen_in_march", "late_scrape"]
    ).agg(
        listings=("id", "size"),
        gone=("gone", "sum"),
        gone_rate=("gone", "mean"),
        median_reviews=("number_of_reviews", "median")
    )

    cohorts["gone_rate"] *= 100

    print("\n=== Coverage and scrape timing ===")
    print(cohorts.round(2).to_string())

    print("\nFinal data checks passed.")


if __name__ == "__main__":
    main()
