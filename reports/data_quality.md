# Data quality report

Data audit for the Activity track (Team 3). Snapshots: 2026-06-15 (build) and
2026-09-19 (test), from Inside Airbnb.

How to reproduce: `make data`, then `make audit`. `make audit` runs
`src/load.py` (builds `data/derived/airbnb.sqlite` from the raw files) and
`src/validate.py` (13 checks, exits with an error if a rule is broken).
Counts marked "raw" were measured on the raw CSV files before loading.

## 1. What was loaded

| File | Snapshot | Raw rows | Loaded | Rejected | Reason for rejection |
|---|---|---:|---:|---:|---|
| listings.csv.gz | June | 4,378 | 4,378 | 0 | |
| reviews.csv.gz | June | 252,910 | 252,417 | 493 | listing not in this snapshot |
| calendar.csv.gz | June | 1,611,110 | 1,597,970 | 13,140 | listing not in this snapshot |
| listings.csv.gz | Sept | 4,368 | 4,368 | 0 | |
| reviews.csv.gz | Sept | 267,731 | 267,731 | 0 | |
| calendar.csv.gz | Sept | 1,594,327 | 1,594,327 | 0 | |

Every raw row is either in a table or in the `rejects` table with a reason
(`load_log` records the counts, and a validation check compares them).
Hosts were moved to their own table: 1,406 hosts in June and 1,395 in September.

Rule used: a row is rejected for broken structure (missing key, duplicate key,
or pointing to a listing that does not exist). A row with a bad value is kept
and the value is stored as NULL, so we do not lose listings.

## 2. Duplicates

| Finding | June | Sept |
|---|---:|---:|
| Duplicate listing `id` | 0 | 0 |
| Fully identical listing rows (raw) | 0 | 0 |
| Listings sharing host, name, latitude and longitude with another listing (raw) | 133 | 132 |
| Review ids that appear under more than one listing | 0 | 300 ids, 1,186 rows |
| Duplicate (`listing_id`, review `id`) | 0 | 0 |
| Duplicate (`listing_id`, `date`) in calendar | 0 | 0 |

- In September, 300 reviews are copied onto up to 7 listings each (same review
  id, date and reviewer). `number_of_reviews` in listings counts these copies, so
  review counts are inflated for those listings. This is why the key of `reviews`
  is (`snapshot`, `listing_id`, `review_id`) and not `review_id` alone.
- About 130 listings look like the same unit listed more than once by one host.
  We keep them, because each has its own id and can disappear on its own, but
  they are not independent observations.
- Orphans in June: 493 reviews belong to 23 listings that are not in
  listings.csv.gz, and 13,140 calendar rows belong to 36 such listings
  (36 x 365). September has none.

## 3. Encodings and formats

| Finding | June | Sept |
|---|---:|---:|
| Listing descriptions containing HTML `<br` tags | 1,714 | 1,732 |
| Review comments containing HTML `<br` tags | 31,126 | 33,310 |
| Review comments containing carriage returns (raw) | 2,146 | 2,148 |
| `amenities` values with `\uXXXX` escape codes (raw) | 2,273 | 2,321 |
| Review comments with broken characters (mojibake, raw) | 1 | 1 |
| Review comments with no text | 70 | 80 |
| `license` starting with `STR-` (raw) | 2,429 | 2,484 |
| `license` starting with `str-` in lower or mixed case (raw) | 98 | 80 |
| `license` saying "Exempt: ..." with a reason (raw) | 576 | 545 |
| `license` with other text, for example numbers starting with `LB-` (raw) | 47 | 47 |
| `license` empty (raw) | 1,228 | 1,212 |
| Licence numbers written in more than one spelling (raw) | 24 | 22 |
| `bathrooms_text` values with no number, like "Half-bath" (raw) | 6 | 5 |
| `bathrooms_text` values that mention "shared" (raw) | 876 | 862 |

- `license` is free text, not a clean code. A bit more than half of the listings
  have an `STR-` number, some of them in lower case. About 13% give a reason for
  being exempt (hotel or motel: 362 in June) and 28% are empty. To use the
  column it has to be grouped (licensed, exempt, empty), and licence numbers
  have to be compared without looking at upper and lower case.
- `bathrooms_text` holds the number and the type in one text, for example
  "1.5 shared baths" (27 different texts in June). The number has to be parsed
  out of it, because the `bathrooms` column is empty for all of September
  (section 4).
- True/false columns are stored as the text `t` / `f`. We load them as 1 / 0.
- Dates are text in `YYYY-MM-DD` form in all files (100% match the pattern).
- 13 columns change type between the snapshots (integer in one, decimal in the
  other), for example `bedrooms`, `minimum_nights` and `maximum_nights`. The
  schema fixes one type per column.
- The text fields are loaded as they are. The HTML tags must be removed before
  any text feature is built.

## 4. Sentinels and placeholder values

| Finding | June | Sept |
|---|---:|---:|
| `maximum_nights` = 2147483647 in listings | 9 | 7 |
| `maximum_nights` = 2147483647 in calendar rows | 2,520 | 2,453 |
| `maximum_nights` = 1125 in listings (Airbnb default for "no limit") | 1,803 | 1,675 |
| `minimum_nights` of exactly 29, 30 or 91 (raw) | 849 / 496 / 303 | 876 / 449 / 303 |
| `minimum_nights` of 28 or more (raw) | 1,843 (42.1%) | 1,817 (41.6%) |
| Columns that are 100% empty (of 90, raw) | 13 | 14 |
| `bathrooms` empty (raw) | 1,030 (23.5%) | 4,368 (100%) |
| `bedrooms` empty | 1,261 (28.8%) | 0 |
| `bedrooms` = 0 | 2 | 529 |
| `beds` empty | 929 (21.2%) | 122 (2.8%) |
| `source` empty | 0 | 3,483 (79.7%) |
| `host_listings_count` different from the host's real number of listings (raw) | 2,347 | 2,276 |

- 2147483647 is the largest 32-bit integer, not a real number of nights. The
  load script stores it as NULL and records the count in `value_fixes`. The
  schema refuses it.
- 1125 is kept: it is a real Airbnb setting, but it means "no limit", so the
  column should not be used as a plain number.
- `minimum_nights` piles up at 29, 30 and 91, and the highest value is 400.
  About 4 listings in 10 ask for 28 nights or more. These are long-stay
  listings, so the column works better as a group (short stay, long stay) than
  as a number.
- Missing values are coded differently in the two snapshots. `bedrooms` is
  empty for 28.8% of listings in June, but in September it is never empty and
  0 appears 529 times. `source` is empty in September where June says
  "city scrape". These columns cannot be compared across snapshots without care.
- The empty columns include `host_since`, `host_response_rate`,
  `host_acceptance_rate`, `instant_bookable` and `neighbourhood`. The data
  dictionary lists them, but they carry no data here. We do not load them.
- `host_listings_count` goes up to 3,750 and does not match the data. We use
  `calculated_host_listings_count`, which matches the real row count for every
  host (checked in `make audit`).

## 5. Price parsing

| Finding | June | Sept |
|---|---:|---:|
| Price stored as text like `$1,234.56` | all | all |
| Non-empty prices that fail to parse | 0 | 0 |
| Price missing | 685 (15.65%) | 882 (20.19%) |
| Lowest / highest price | $7.50 / $3,689.38 | $30.44 / $4,815.00 |
| Prices under $30 | 108 (72 under $20) | 0 |
| Price equal to `price_quote_price_per_night` (raw) | 3,693 of 3,693 | 3,481 of 3,486 |
| Price quotes for a stay of 1 night (raw) | 1,543 | 1,549 |
| Price quotes for a stay of 28 nights or more (raw) | 1,293 (35.0%) | 1,133 (32.5%) |

- `price` is not a fixed nightly rate. It is the per-night price of one quoted
  stay. The quotes differ in length and date: in June, 1,543 are for one night
  and 1,293 for 28 nights or more, on 209 different check-in dates up to July
  2027. A monthly quote can include a long-stay discount, so the prices of
  short-stay and long-stay listings are not directly comparable.
- June has 108 prices under $30 and September has none. The low end is not
  priced the same way in the two snapshots, so price should not be compared
  across snapshots without care.

Missing price is not random:

| Group | June missing | Sept missing |
|---|---:|---:|
| `availability_365` = 0 | 341 of 341 (100%) | 447 of 483 (92.5%) |
| `availability_365` > 0 | 344 of 4,037 (8.5%) | 435 of 3,885 (11.2%) |
| `source` = "previous scrape" | 498 of 846 (58.9%) | 577 of 885 (65.2%) |
| other rows | 187 of 3,532 (5.3%) | 305 of 3,483 (8.8%) |

- Price is missing for all June listings with no open dates and for most
  "previous scrape" rows. No open dates can mean inactive, fully booked or
  blocked, so a missing price is not proof of inactivity. It does not go with
  leaving either: 7.9% of June listings with no price are gone in September
  (54 of 685), against 9.9% of those with a price (364 of 3,693). We keep these
  rows and store NULL. Dropping them would remove one listing in six, and not
  at random.
- calendar.csv.gz has no price column in these snapshots, so price over time
  cannot be studied.

## 6. Snapshot timing and leakage

| `last_scraped` | `source` | Listings |
|---|---|---:|
| 2026-06-15 | city scrape | 628 |
| 2026-06-16 | city scrape | 2,904 |
| 2026-07-06 | previous scrape | 846 |
| 2026-09-19 | (empty) | 607 |
| 2026-09-20 | (empty) | 2,876 |
| 2026-09-20 | previous scrape | 885 |

- The "June 15" snapshot was collected up to 2026-07-06. 846 June rows (19.3%)
  are marked "previous scrape" and dated three weeks later.
- The late dates affect every column, not only reviews. Price, availability and
  host facts describe the day in `last_scraped`: June 16 for 2,904 listings,
  July 6 for 846. Reviews have dates and can be cut back to June 15. These
  columns cannot. The 846 late rows also leave more often (12.5% against 8.8%),
  so the model should be run with and without them.
- A listing's calendar starts on the day it was scraped: June 15 for 629
  listings, June 16 for 2,903 and July 6 for 846.
- 44 June listings have a `last_review` after June 15, and 81 loaded June
  reviews are dated after June 15 (latest 2026-07-04). Features for the model
  must use a cutoff date of 2026-06-15, or they will use information from after
  the snapshot date.
- Review scores, `first_review` and `last_review` are missing for exactly the
  listings with 0 reviews: 901 in June (20.6%) and 789 in September (18.1%).
  This is missing by design, not at random.

## 7. Consistency between files and snapshots

| Finding | Count |
|---|---:|
| `number_of_reviews` different from the rows in reviews.csv.gz | 0 in both |
| `availability_365` different from the open days in calendar | 0 in June, 39 in Sept |
| Listings with 366 calendar days instead of 365 | 0 in June, 7 in Sept |
| Listings whose `host_id` changed between snapshots | 7 |
| Listings whose `number_of_reviews` went down | 2 |
| June listings with no host facts (18 listings, 7 hosts) | 18 |

## 8. What this means for our outcome

- 418 of the 4,378 June listings (9.5%) are not in September. 408 September
  listings are new. 3,960 ids are in both.
- The outcome "gone" is measured on ids. Because the same unit can be listed
  twice (section 2) and listing owners can change (section 7), a listing that is
  "gone" may still be on Airbnb under a new id.

## 9. Corrections to the data card

The audit showed two numbers in the data card were wrong. Both are corrected in
`data/README.md`.

- listings.csv.gz has 90 columns, not "about 75".
- reviews.csv.gz has about 250,000 to 270,000 rows per snapshot, not "tens of thousands".

## 10. March snapshot (2026-03-28)

Added so the Activity track has two snapshot pairs: March -> June to train and
June -> September to test. Numbers from `python src/audit_numbers.py`.

- **Same 90 columns** as June and September.
- **Partial scrape:** 1,881 listings and 741 hosts, against about 4,400 listings and
  1,400 hosts in June and September. The March listings are more established (median 52
  reviews against 13 in June; 76% entire homes against 69%). The training pair
  therefore covers a narrower population than the test pair.
- **`price` is empty in every March row.** It cannot be used as a feature.
- **No late scrapes:** every March row was scraped on 2026-03-28 and marked "city scrape",
  so the June cutoff rule (reviews up to the snapshot date, `late_scrape` flag) changes
  nothing in March. In June it flags the 846 "previous scrape" rows.
- **`bedrooms` coding:** March and September record "no bedroom" as 0 (258 and 529 rows)
  and have no empty values. June has 1,261 empty values and only 2 zeros; the same June
  listings show 0 (475) or 1 (688) bedrooms in September.
- **`source` coding:** March has only "city scrape", June "city scrape" and "previous
  scrape", September empty and "previous scrape". `source` is not used as a feature;
  `late_scrape` is computed from dates instead.
- **Outcome:** 7.1% of March listings are gone by June, against 9.5% of June listings by
  September. The `dormant` rule hardly fires in March -> June (0.2% against 8.5%), so
  `gone` stays the primary outcome.


## 11. Final independent data validation

The final data checks independently reconstruct the gone
outcome using listing-ID membership in the next snapshot.

| Snapshot pair | Listings | Gone | Label mismatches |
|---|---:|---:|---:|
| March to June | 1881 | 134 | 0 |
| June to September | 4378 | 418 | 0 |

All 6,259 modeling rows match the independently
reconstructed outcome. Listing IDs are unique within
each modeling snapshot, and modeling coverage matches
the corresponding SQLite listing table.

The calendar features use the first 90 calendar records
within each listing and snapshot. These records represent
availability observed at scrape time, rather than realized
future bookings. However, late-scraped June records may
contain information unavailable on June 15. Excluding
flagged late records does not eliminate the one-day
timing difference for June 16 observations.

Additional review-history and cohort analyses are
documented in reports/eda.md.

Reproduce the final checks with:

    make eda

These retrospective checks do not modify the locked model
or its September evaluation results.
