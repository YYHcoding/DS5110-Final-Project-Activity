-- Schema for the Boston Airbnb activity audit (SQLite).
-- Both snapshots live in one database, so every table has a snapshot column
-- and every key includes it.

-- SQLite ignores foreign keys unless this is switched on for each connection.
PRAGMA foreign_keys = ON;

-- One row per scrape.
CREATE TABLE snapshots (
    snapshot TEXT PRIMARY KEY,                                -- scrape date, 'YYYY-MM-DD'
    role     TEXT NOT NULL CHECK (role IN ('build', 'test'))  -- how we use this scrape
);

-- One row per neighbourhood polygon in neighbourhoods.geojson.
CREATE TABLE neighbourhoods (
    neighbourhood TEXT PRIMARY KEY
);

-- One row per host per snapshot (hosts normalized out of listings).
-- Host names, photos and URLs are left out on purpose.
CREATE TABLE hosts (
    snapshot          TEXT    NOT NULL REFERENCES snapshots (snapshot),
    host_id           INTEGER NOT NULL,
    is_superhost      INTEGER CHECK (is_superhost IN (0, 1)),       -- raw 't'/'f'; NULL = unknown
    identity_verified INTEGER CHECK (identity_verified IN (0, 1)),
    has_profile_pic   INTEGER CHECK (has_profile_pic IN (0, 1)),
    n_listings        INTEGER NOT NULL CHECK (n_listings >= 1),     -- from calculated_host_listings_count
    PRIMARY KEY (snapshot, host_id)
);

-- One row per listing per snapshot. 28 of the 90 raw columns are kept.
CREATE TABLE listings (
    snapshot             TEXT    NOT NULL REFERENCES snapshots (snapshot),
    id                   INTEGER NOT NULL,
    host_id              INTEGER NOT NULL,
    last_scraped         TEXT    NOT NULL CHECK (last_scraped GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    source               TEXT    CHECK (source IN ('city scrape', 'previous scrape')),
    neighbourhood        TEXT    NOT NULL REFERENCES neighbourhoods (neighbourhood),
    latitude             REAL    NOT NULL CHECK (latitude BETWEEN 42.2 AND 42.5),    -- Boston area
    longitude            REAL    NOT NULL CHECK (longitude BETWEEN -71.3 AND -70.9),
    property_type        TEXT,
    room_type            TEXT    NOT NULL CHECK (room_type IN ('Entire home/apt', 'Private room', 'Hotel room', 'Shared room')),
    accommodates         INTEGER CHECK (accommodates >= 1),
    bathrooms_text       TEXT,
    bedrooms             INTEGER CHECK (bedrooms >= 0),
    beds                 INTEGER CHECK (beds >= 0),
    price                REAL    CHECK (price > 0),                                  -- raw '$1,234.56' parsed to a number
    minimum_nights       INTEGER CHECK (minimum_nights >= 1),
    maximum_nights       INTEGER CHECK (maximum_nights >= 1 AND maximum_nights < 2147483647),  -- placeholder stored as NULL
    has_availability     INTEGER CHECK (has_availability IN (0, 1)),
    availability_30      INTEGER CHECK (availability_30 BETWEEN 0 AND 30),
    availability_365     INTEGER CHECK (availability_365 BETWEEN 0 AND 365),
    number_of_reviews    INTEGER NOT NULL CHECK (number_of_reviews >= 0),
    number_of_reviews_ltm INTEGER CHECK (number_of_reviews_ltm >= 0),
    first_review         TEXT,
    last_review          TEXT,
    review_scores_rating REAL    CHECK (review_scores_rating BETWEEN 1 AND 5),
    reviews_per_month    REAL    CHECK (reviews_per_month > 0),
    license              TEXT,
    description          TEXT,                                                       -- raw text, still contains HTML tags
    PRIMARY KEY (snapshot, id),
    FOREIGN KEY (snapshot, host_id) REFERENCES hosts (snapshot, host_id),
    CHECK (first_review <= last_review)
);

-- One row per review per listing per snapshot.
-- The same review_id can appear under several listings, so listing_id is part of the key.
-- Reviewer names are left out on purpose.
CREATE TABLE reviews (
    snapshot    TEXT    NOT NULL,
    listing_id  INTEGER NOT NULL,
    review_id   INTEGER NOT NULL,
    date        TEXT    NOT NULL CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    reviewer_id INTEGER,
    comments    TEXT,
    PRIMARY KEY (snapshot, listing_id, review_id),
    FOREIGN KEY (snapshot, listing_id) REFERENCES listings (snapshot, id)
);

-- One row per listing per calendar date per snapshot.
CREATE TABLE calendar (
    snapshot       TEXT    NOT NULL,
    listing_id     INTEGER NOT NULL,
    date           TEXT    NOT NULL CHECK (date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    available      INTEGER NOT NULL CHECK (available IN (0, 1)),
    minimum_nights INTEGER CHECK (minimum_nights >= 1),
    maximum_nights INTEGER CHECK (maximum_nights >= 1 AND maximum_nights < 2147483647),
    PRIMARY KEY (snapshot, listing_id, date),
    FOREIGN KEY (snapshot, listing_id) REFERENCES listings (snapshot, id)
);

-- One row per raw row that the load script refused, with the reason.
CREATE TABLE rejects (
    reject_id   INTEGER PRIMARY KEY,
    snapshot    TEXT NOT NULL,
    source_file TEXT NOT NULL,
    reason      TEXT NOT NULL,
    raw_row     TEXT NOT NULL            -- the refused row as JSON
);

-- One row per raw file per snapshot: every raw row is either loaded or rejected.
CREATE TABLE load_log (
    snapshot    TEXT    NOT NULL REFERENCES snapshots (snapshot),
    source_file TEXT    NOT NULL,
    n_raw       INTEGER NOT NULL,
    n_loaded    INTEGER NOT NULL,
    n_rejected  INTEGER NOT NULL,
    PRIMARY KEY (snapshot, source_file),
    CHECK (n_raw = n_loaded + n_rejected)
);

-- One row per value rule the load script applied: the row is kept, the bad value is stored as NULL.
CREATE TABLE value_fixes (
    snapshot    TEXT    NOT NULL REFERENCES snapshots (snapshot),
    source_file TEXT    NOT NULL,
    column_name TEXT    NOT NULL,
    rule        TEXT    NOT NULL,
    n_rows      INTEGER NOT NULL,
    PRIMARY KEY (snapshot, source_file, column_name, rule)
);
