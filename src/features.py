"""Build the modeling table: one row per listing per pair of consecutive snapshots.

Features come only from the earlier snapshot; labels come from the next one.

"""
import sqlite3
from pathlib import Path

import pandas as pd

DB = Path("data/derived/airbnb.sqlite")
CALENDAR_SQL = Path("sql/calendar_features.sql")
OUT = Path("data/derived/model_table.parquet")

LISTINGS_SQL = """
SELECT l.snapshot, l.id, l.host_id, l.last_scraped, l.source, l.neighbourhood, l.room_type,
       l.accommodates, l.bedrooms, l.beds, l.price, l.minimum_nights,
       l.availability_30, l.availability_365, l.number_of_reviews AS reviews_at_scrape,
       l.number_of_reviews_ltm, l.review_scores_rating, l.reviews_per_month,
       l.license, l.description,
       h.is_superhost, h.n_listings AS host_n_listings
FROM listings l
JOIN hosts h ON h.snapshot = l.snapshot AND h.host_id = l.host_id
"""

# Reviews up to the cutoff (the snapshot date) only.
REVIEWS_SQL = """
SELECT snapshot, listing_id AS id, COUNT(*) AS number_of_reviews,
       MIN(date) AS first_review, MAX(date) AS last_review
FROM reviews
WHERE date <= snapshot
GROUP BY snapshot, listing_id
"""


def check_rows(before, after, join):
    """Every join here is many-to-one or one-to-one, so the row count must not change."""
    assert before == after, f"{join}: {before:,} rows became {after:,}"
    print(f"  {join}: {after:,} rows, unchanged")


def build_features(con):
    """Listing, host and calendar features for every listing in every snapshot."""
    n_listings = con.execute("SELECT COUNT(*) FROM listings").fetchone()[0]
    df = pd.read_sql(LISTINGS_SQL, con)
    check_rows(n_listings, len(df), "listings JOIN hosts (many-to-one)")

    calendar = pd.read_sql(CALENDAR_SQL.read_text(), con)
    merged = df.merge(calendar, left_on=["snapshot", "id"], right_on=["snapshot", "listing_id"],
                      how="left", validate="one_to_one").drop(columns="listing_id")
    check_rows(len(df), len(merged), "listings LEFT JOIN calendar features (one-to-one)")
    reviews = pd.read_sql(REVIEWS_SQL, con)
    merged = merged.merge(reviews, on=["snapshot", "id"], how="left", validate="one_to_one")
    check_rows(len(df), len(merged), "listings LEFT JOIN reviews before cutoff (one-to-one)")
    df = merged
    df["number_of_reviews"] = df["number_of_reviews"].fillna(0).astype(int)

    # Review time features are measured from the snapshot date (the cutoff).
    cutoff = pd.to_datetime(df["snapshot"])
    df["days_since_last_review"] = (cutoff - pd.to_datetime(df["last_review"])).dt.days
    df["days_since_first_review"] = (cutoff - pd.to_datetime(df["first_review"])).dt.days
    df["late_scrape"] = ((pd.to_datetime(df["last_scraped"]) - cutoff).dt.days > 1).astype(int)
    df["has_license"] = df["license"].notna().astype(int)

    df["description"] = df["description"].str.replace(r"<[^>]+>", " ", regex=True).str.strip()
    df["description_words"] = df["description"].fillna("").str.split().str.len()

    return df.drop(columns=["last_scraped", "first_review", "last_review", "license"])


def add_labels(con, df):
    """Pair each snapshot with the next one and label its listings from the later one."""
    snapshots = [row[0] for row in con.execute("SELECT snapshot FROM snapshots ORDER BY snapshot")]
    later = pd.read_sql("SELECT snapshot, id, number_of_reviews AS next_reviews, "
                        "availability_365 AS next_availability FROM listings", con)
    pairs = []
    for early, late in zip(snapshots, snapshots[1:]):
        x = df[df["snapshot"] == early]
        y = later[later["snapshot"] == late].drop(columns="snapshot")
        m = x.merge(y, on="id", how="left", validate="one_to_one")
        check_rows(len(x), len(m), f"{early} listings LEFT JOIN {late} listings (one-to-one)")

        m["next_snapshot"] = late
        m["gone"] = m["next_reviews"].isna().astype(int)
        m["dormant"] = ((m["gone"] == 0)
                        & (m["next_reviews"] <= m["reviews_at_scrape"])   # no new reviews
                        & (m["next_availability"] == 0)).astype(int)     # no open days
        m["gone_or_dormant"] = m["gone"] | m["dormant"]
        pairs.append(m.drop(columns=["next_reviews", "next_availability", "reviews_at_scrape"]))
    return pd.concat(pairs, ignore_index=True)


def main():
    con = sqlite3.connect(DB)
    print("Building features")
    table = add_labels(con, build_features(con))
    con.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(OUT, index=False)
    summary = table.groupby(["snapshot", "next_snapshot"])[["gone", "dormant", "gone_or_dormant", "late_scrape"]]
    print("\nListings and label rates per pair:")
    print(summary.agg(["size", "mean"]).round(3).to_string())
    print(f"\nWrote {OUT} ({len(table):,} rows, {table.shape[1]} columns)")


if __name__ == "__main__":
    main()
