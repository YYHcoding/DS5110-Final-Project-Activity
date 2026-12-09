"""Load both raw Airbnb snapshots into one SQLite database.

Run from the repo root:  python src/load.py

Every raw row ends up in exactly one place: a table, or `rejects` with a reason.
Rows with broken structure (missing key, duplicate key, pointing to a listing
that does not exist) are rejected. Rows with a bad value (placeholder number,
unreadable price) are kept and the value is stored as NULL.
"""

import json
import sqlite3
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
DB = Path("data/derived/airbnb.sqlite")
SCHEMA = Path("sql/schema.sql")
# build: used to train (March -> June pair); test: label for the June -> September pair
SNAPSHOTS = {"2026-03-28": "build", "2026-06-15": "build", "2026-09-19": "test"}
PLACEHOLDER = 2147483647  # largest 32-bit integer; Airbnb uses it for "no maximum"


def to_flag(col):
    """Turn 't'/'f' text into 1/0. Anything else becomes missing."""
    return col.map({"t": 1, "f": 0})


def to_price(col):
    """Turn '$1,234.56' text into the number 1234.56. Unreadable text becomes missing."""
    text = col.astype("string").str.replace("[$,]", "", regex=True)
    return pd.to_numeric(text, errors="coerce").astype(float)


def reject(con, snapshot, source_file, df, bad, reason):
    """Write the rows marked in `bad` to the rejects table and return the other rows."""
    rows = df[bad]
    if len(rows) > 0:
        rejects = pd.DataFrame(
            {
                "snapshot": snapshot,
                "source_file": source_file,
                "reason": reason,
                "raw_row": rows.to_json(orient="records", lines=True).splitlines(),
            }
        )
        rejects.to_sql("rejects", con, if_exists="append", index=False)
        print(f"  rejected {len(rows):>9,} rows from {source_file}: {reason}")
    return df[~bad]


def blank_placeholder(con, snapshot, source_file, col):
    """Replace the placeholder number with missing, and record how many rows were changed."""
    is_placeholder = col == PLACEHOLDER
    log_fix(con, snapshot, source_file, col.name, f"{PLACEHOLDER} stored as NULL", is_placeholder.sum())
    return col.mask(is_placeholder)


def log_fix(con, snapshot, source_file, column_name, rule, n_rows):
    """Record one value rule in value_fixes."""
    con.execute(
        "INSERT INTO value_fixes VALUES (?, ?, ?, ?, ?)",
        (snapshot, source_file, column_name, rule, int(n_rows)),
    )
    print(f"  blanked  {int(n_rows):>9,} values in {source_file}.{column_name}: {rule}")


def log_load(con, snapshot, source_file, n_raw, n_loaded):
    """Record how many raw rows were loaded and how many were rejected."""
    con.execute(
        "INSERT INTO load_log VALUES (?, ?, ?, ?, ?)",
        (snapshot, source_file, n_raw, n_loaded, n_raw - n_loaded),
    )
    print(f"  loaded   {n_loaded:>9,} of {n_raw:,} rows from {source_file}")


def load_neighbourhoods(con):
    """Load the neighbourhood names found in the geojson files of all snapshots."""
    names = set()
    for snapshot in SNAPSHOTS:
        geojson = json.loads((RAW / snapshot / "neighbourhoods.geojson").read_text())
        for feature in geojson["features"]:
            names.add(feature["properties"]["neighbourhood"])
    con.executemany("INSERT INTO neighbourhoods VALUES (?)", [(name,) for name in sorted(names)])
    return names


def load_listings(con, snapshot, neighbourhoods):
    """Load listings.csv.gz into the hosts and listings tables. Return the loaded listing ids."""
    source_file = "listings.csv.gz"
    raw = pd.read_csv(RAW / snapshot / source_file, low_memory=False)

    df = raw
    df = reject(con, snapshot, source_file, df, df["id"].isna() | df["host_id"].isna(), "missing id or host_id")
    df = reject(con, snapshot, source_file, df, df.duplicated("id"), "duplicate id")
    df = reject(
        con, snapshot, source_file, df,
        ~df["neighbourhood_cleansed"].isin(neighbourhoods),
        "neighbourhood not in geojson",
    )

    # Hosts: the host facts are repeated on every listing row, so keep one copy per host.
    # drop_duplicates() compares whole rows: if one host had two different sets of facts,
    # both rows would stay and the primary key would stop the load.
    hosts = pd.DataFrame(
        {
            "snapshot": snapshot,
            "host_id": df["host_id"],
            "is_superhost": to_flag(df["host_is_superhost"]),
            "identity_verified": to_flag(df["host_identity_verified"]),
            "has_profile_pic": to_flag(df["host_has_profile_pic"]),
            "n_listings": df["calculated_host_listings_count"],
        }
    ).drop_duplicates()
    hosts.to_sql("hosts", con, if_exists="append", index=False)

    price = to_price(df["price"])
    unreadable = price.isna() & df["price"].notna()
    log_fix(con, snapshot, source_file, "price", "unreadable price text stored as NULL", unreadable.sum())

    listings = pd.DataFrame(
        {
            "snapshot": snapshot,
            "id": df["id"],
            "host_id": df["host_id"],
            "last_scraped": df["last_scraped"],
            "source": df["source"],
            "neighbourhood": df["neighbourhood_cleansed"],
            "latitude": df["latitude"],
            "longitude": df["longitude"],
            "property_type": df["property_type"],
            "room_type": df["room_type"],
            "accommodates": df["accommodates"],
            "bathrooms_text": df["bathrooms_text"],
            "bedrooms": df["bedrooms"],
            "beds": df["beds"],
            "price": price,
            "minimum_nights": df["minimum_nights"],
            "maximum_nights": blank_placeholder(con, snapshot, source_file, df["maximum_nights"]),
            "has_availability": to_flag(df["has_availability"]),
            "availability_30": df["availability_30"],
            "availability_365": df["availability_365"],
            "number_of_reviews": df["number_of_reviews"],
            "number_of_reviews_ltm": df["number_of_reviews_ltm"],
            "first_review": df["first_review"],
            "last_review": df["last_review"],
            "review_scores_rating": df["review_scores_rating"],
            "reviews_per_month": df["reviews_per_month"],
            "license": df["license"],
            "description": df["description"],
        }
    )
    listings.to_sql("listings", con, if_exists="append", index=False)
    log_load(con, snapshot, source_file, len(raw), len(listings))
    return set(listings["id"])


def load_reviews(con, snapshot, listing_ids):
    """Load reviews.csv.gz into the reviews table."""
    source_file = "reviews.csv.gz"
    raw = pd.read_csv(RAW / snapshot / source_file)

    df = raw
    missing_key = df["listing_id"].isna() | df["id"].isna() | df["date"].isna()
    df = reject(con, snapshot, source_file, df, missing_key, "missing listing_id, id or date")
    df = reject(con, snapshot, source_file, df, df.duplicated(["listing_id", "id"]), "duplicate listing_id and id")
    df = reject(con, snapshot, source_file, df, ~df["listing_id"].isin(listing_ids), "listing not in this snapshot")

    reviews = pd.DataFrame(
        {
            "snapshot": snapshot,
            "listing_id": df["listing_id"],
            "review_id": df["id"],
            "date": df["date"],
            "reviewer_id": df["reviewer_id"],
            "comments": df["comments"],
        }
    )
    reviews.to_sql("reviews", con, if_exists="append", index=False)
    log_load(con, snapshot, source_file, len(raw), len(reviews))


def load_calendar(con, snapshot, listing_ids):
    """Load calendar.csv.gz into the calendar table."""
    source_file = "calendar.csv.gz"
    raw = pd.read_csv(RAW / snapshot / source_file)

    df = raw
    df = reject(con, snapshot, source_file, df, df["listing_id"].isna() | df["date"].isna(), "missing listing_id or date")
    df = reject(con, snapshot, source_file, df, ~df["available"].isin(["t", "f"]), "available is not t or f")
    df = reject(con, snapshot, source_file, df, df.duplicated(["listing_id", "date"]), "duplicate listing_id and date")
    df = reject(con, snapshot, source_file, df, ~df["listing_id"].isin(listing_ids), "listing not in this snapshot")

    calendar = pd.DataFrame(
        {
            "snapshot": snapshot,
            "listing_id": df["listing_id"],
            "date": df["date"],
            "available": to_flag(df["available"]),
            "minimum_nights": df["minimum_nights"],
            "maximum_nights": blank_placeholder(con, snapshot, source_file, df["maximum_nights"]),
        }
    )
    calendar.to_sql("calendar", con, if_exists="append", index=False)
    log_load(con, snapshot, source_file, len(raw), len(calendar))


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)  # always rebuild from the raw files
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA.read_text())

    neighbourhoods = load_neighbourhoods(con)
    for snapshot, role in SNAPSHOTS.items():
        print(f"Snapshot {snapshot} ({role})")
        con.execute("INSERT INTO snapshots VALUES (?, ?)", (snapshot, role))
        listing_ids = load_listings(con, snapshot, neighbourhoods)
        load_reviews(con, snapshot, listing_ids)
        load_calendar(con, snapshot, listing_ids)

    con.commit()
    con.close()
    print(f"Wrote {DB}")


if __name__ == "__main__":
    main()
