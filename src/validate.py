"""Validation suite for the audit database.

Run from the repo root, after src/load.py:  python src/validate.py

Each check is a SQL query that counts the rows breaking one rule.
0 means the rule holds. If any check is above 0, the script exits with an
error code, which makes `make audit` fail.
"""

import sqlite3
import sys
from pathlib import Path

DB = Path("data/derived/airbnb.sqlite")

# (rule in words, query that counts the rows breaking it)
CHECKS = [
    (
        "each of the 9 expected raw files was loaded with at least one row",
        """
        WITH expected(snapshot, source_file) AS (
            VALUES ('2026-03-28', 'listings.csv.gz'),
                   ('2026-03-28', 'reviews.csv.gz'),
                   ('2026-03-28', 'calendar.csv.gz'),
                   ('2026-06-15', 'listings.csv.gz'),
                   ('2026-06-15', 'reviews.csv.gz'),
                   ('2026-06-15', 'calendar.csv.gz'),
                   ('2026-09-19', 'listings.csv.gz'),
                   ('2026-09-19', 'reviews.csv.gz'),
                   ('2026-09-19', 'calendar.csv.gz')
        )
        SELECT COUNT(*) FROM expected AS e
        WHERE NOT EXISTS (
            SELECT 1 FROM load_log AS l
            WHERE l.snapshot = e.snapshot
              AND l.source_file = e.source_file
              AND l.n_loaded > 0
        )
        """,
    ),
    (
        "load_log holds those 9 files and nothing else",
        "SELECT ABS(COUNT(*) - 9) FROM load_log",
    ),
    (
        "load_log matches the real row counts in listings, reviews and calendar",
        """
        SELECT COUNT(*) FROM load_log AS l
        WHERE n_loaded <> CASE source_file
            WHEN 'listings.csv.gz' THEN (SELECT COUNT(*) FROM listings AS t WHERE t.snapshot = l.snapshot)
            WHEN 'reviews.csv.gz'  THEN (SELECT COUNT(*) FROM reviews  AS t WHERE t.snapshot = l.snapshot)
            WHEN 'calendar.csv.gz' THEN (SELECT COUNT(*) FROM calendar AS t WHERE t.snapshot = l.snapshot)
        END
        """,
    ),
    (
        "every raw row that was not loaded is in rejects",
        """
        SELECT COUNT(*) FROM load_log AS l
        WHERE n_rejected <> (
            SELECT COUNT(*) FROM rejects AS r
            WHERE r.snapshot = l.snapshot AND r.source_file = l.source_file
        )
        """,
    ),
    (
        "no row points to a snapshot, host, neighbourhood or listing that does not exist",
        "SELECT COUNT(*) FROM pragma_foreign_key_check",
    ),
    (
        "hosts.n_listings equals the number of listings of that host",
        """
        SELECT COUNT(*) FROM hosts AS h
        WHERE n_listings <> (
            SELECT COUNT(*) FROM listings AS l
            WHERE l.snapshot = h.snapshot AND l.host_id = h.host_id
        )
        """,
    ),
    (
        "listings.number_of_reviews equals the number of rows in reviews",
        """
        SELECT COUNT(*) FROM listings AS l
        WHERE number_of_reviews <> (
            SELECT COUNT(*) FROM reviews AS r
            WHERE r.snapshot = l.snapshot AND r.listing_id = l.id
        )
        """,
    ),
    (
        "a listing has review dates and a rating only if it has reviews",
        """
        SELECT COUNT(*) FROM listings
        WHERE (number_of_reviews = 0) <> (first_review IS NULL)
           OR (number_of_reviews = 0) <> (last_review IS NULL)
           OR (number_of_reviews = 0 AND review_scores_rating IS NOT NULL)
        """,
    ),
    (
        "no listing was scraped before its snapshot date",
        "SELECT COUNT(*) FROM listings WHERE last_scraped < snapshot",
    ),
    (
        "no review is dated after the day its listing was scraped",
        """
        SELECT COUNT(*) FROM reviews AS r
        JOIN listings AS l ON l.snapshot = r.snapshot AND l.id = r.listing_id
        WHERE r.date > l.last_scraped
        """,
    ),
    (
        "every listing has 365 or 366 calendar days",
        """
        SELECT COUNT(*) FROM listings AS l
        WHERE (
            SELECT COUNT(*) FROM calendar AS c
            WHERE c.snapshot = l.snapshot AND c.listing_id = l.id
        ) NOT IN (365, 366)
        """,
    ),
    (
        "calendar days of each listing are consecutive",
        """
        SELECT COUNT(*) FROM (
            SELECT julianday(date) - julianday(LAG(date) OVER (
                       PARTITION BY snapshot, listing_id ORDER BY date)) AS gap
            FROM calendar
        )
        WHERE gap <> 1
        """,
    ),
    (
        "no calendar day is before its snapshot date",
        "SELECT COUNT(*) FROM calendar WHERE date < snapshot",
    ),
]


def run_checks(con):
    """Run every check and return a list of (rule, number of rows breaking it)."""
    return [(rule, con.execute(query).fetchone()[0]) for rule, query in CHECKS]


def main():
    con = sqlite3.connect(DB)
    results = run_checks(con)
    con.close()

    for rule, n_bad in results:
        status = "PASS" if n_bad == 0 else "FAIL"
        print(f"{status}  {rule}" + ("" if n_bad == 0 else f"  ({n_bad:,} rows)"))

    n_failed = sum(n_bad != 0 for _, n_bad in results)
    print(f"{len(results) - n_failed} of {len(results)} checks passed")
    if n_failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
