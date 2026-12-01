"""Tests for the audit: the schema refuses bad rows, and the validation suite
fails when a rule is broken.

Run from the repo root:  python -m pytest
Each test builds a tiny database in memory, so no raw data is needed.
"""

import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from validate import run_checks  # noqa: E402

# One valid listing: the 28 columns of the listings table, in order.
GOOD_LISTING = (
    "2026-06-15", 1, 7, "2026-06-15", "city scrape", "Downtown", 42.35, -71.06,
    "Entire rental unit", "Entire home/apt", 2, "1 bath", 1, 1, 150.0, 2, 30, 1,
    10, 200, 0, 0, None, None, None, None, None, "A flat",
)
INSERT_LISTING = "INSERT INTO listings VALUES (" + ", ".join("?" * len(GOOD_LISTING)) + ")"


@pytest.fixture
def con():
    """A database in memory with the schema, one host and one valid listing."""
    con = sqlite3.connect(":memory:")
    con.executescript((ROOT / "sql" / "schema.sql").read_text())
    con.execute("INSERT INTO snapshots VALUES ('2026-06-15', 'build')")
    con.execute("INSERT INTO neighbourhoods VALUES ('Downtown')")
    con.execute("INSERT INTO hosts VALUES ('2026-06-15', 7, 1, 1, 1, 1)")
    con.execute(INSERT_LISTING, GOOD_LISTING)
    yield con
    con.close()


def with_change(position, value):
    """Return the valid listing with a new id and one value changed."""
    row = list(GOOD_LISTING)
    row[1] = 2
    row[position] = value
    return row


def test_duplicate_listing_key_is_refused(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(INSERT_LISTING, GOOD_LISTING)


def test_listing_with_unknown_host_is_refused(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(INSERT_LISTING, with_change(2, 999))


def test_placeholder_maximum_nights_is_refused(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(INSERT_LISTING, with_change(16, 2147483647))


def test_negative_price_is_refused(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(INSERT_LISTING, with_change(14, -5.0))


def test_review_for_unknown_listing_is_refused(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO reviews VALUES ('2026-06-15', 999, 1, '2026-05-01', 1, 'Nice')")


def test_validation_fails_when_review_count_is_wrong(con):
    rule = "listings.number_of_reviews equals the number of rows in reviews"
    assert dict(run_checks(con))[rule] == 0
    con.execute("UPDATE listings SET number_of_reviews = 3")
    assert dict(run_checks(con))[rule] == 1


def test_validation_fails_when_host_listing_count_is_wrong(con):
    rule = "hosts.n_listings equals the number of listings of that host"
    assert dict(run_checks(con))[rule] == 0
    con.execute("UPDATE hosts SET n_listings = 5")
    assert dict(run_checks(con))[rule] == 1
