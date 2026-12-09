"""Print every number cited in reports/data_quality.md (section 10) and reports/missingness.md.

Run from the repo root after `make features`:  python src/audit_numbers.py
"""
import sqlite3

import pandas as pd

SNAPSHOTS = ["2026-03-28", "2026-06-15", "2026-09-19"]
KEY = ["price", "bedrooms", "beds", "review_scores_rating", "description", "is_superhost"]


def pct(n, total):
    return f"{n:,} ({100 * n / total:.1f}%)"


# --- Part 1: how the raw snapshots are coded (data_quality.md, section 10) ---
raw = {s: pd.read_csv(f"data/raw/{s}/listings.csv.gz", low_memory=False) for s in SNAPSHOTS}
print("Same columns in every snapshot:", len({frozenset(df.columns) for df in raw.values()}) == 1)

for s, df in raw.items():
    late = (pd.to_datetime(df["last_scraped"]) - pd.Timestamp(s)).dt.days > 1
    print(f"\n== {s}: {len(df):,} listings, {df['host_id'].nunique():,} hosts")
    print("  late scrapes:", late.sum(), "| source:", df["source"].fillna("(empty)").value_counts().to_dict())
    print("  price empty:", df["price"].isna().sum(), "| bedrooms empty:", df["bedrooms"].isna().sum(),
          "| bedrooms = 0:", (df["bedrooms"] == 0).sum())
    print("  median reviews:", df["number_of_reviews"].median(),
          "| entire homes:", f"{(df['room_type'] == 'Entire home/apt').mean():.0%}")

for early, late in zip(SNAPSHOTS, SNAPSHOTS[1:]):
    print(f"{early} -> {late}: gone rate {1 - raw[early]['id'].isin(raw[late]['id']).mean():.1%}")

june, sept = raw["2026-06-15"], raw["2026-09-19"]
empty = june.loc[june["bedrooms"].isna(), ["id"]].merge(sept[["id", "bedrooms"]], on="id")
print("June empty bedrooms, as coded in September:", empty["bedrooms"].value_counts().sort_index().to_dict())

# --- Part 2: missingness in the modeling table (missingness.md) ---
table = pd.read_parquet("data/derived/model_table.parquet")
march = table[table["snapshot"] == "2026-03-28"]
print(f"\n== March features (training pair), {len(march):,} listings, missing:")
print({c: pct(march[c].isna().sum(), len(march)) for c in KEY})

t = table[table["snapshot"] == "2026-06-15"]
print(f"\n== June features (test pair), {len(t):,} listings")
missing = t.isna().sum()
print("Missing:", {c: pct(n, len(t)) for c, n in missing[missing > 0].items()})
print("No reviews:", (t["number_of_reviews"] == 0).sum(),
      "| complete-case would drop:", pct(t[KEY].isna().any(axis=1).sum(), len(t)))

for col in KEY:
    summary = t.groupby(t[col].isna().map({False: "present", True: "missing"})).agg(
        n=("gone", "size"), gone=("gone", "mean"),
        open_next_90d=("share_available_90d", "mean"),
        zero_open_days_in_year=("availability_365", lambda s: (s == 0).mean()),
        reviews_last_12m=("number_of_reviews_ltm", "mean"))
    print(f"\n{col}\n{summary.round(3).to_string()}")

print("\nBedrooms missing by room type:",
      t.groupby("room_type")["bedrooms"].apply(lambda s: round(s.isna().mean(), 3)).to_dict())
