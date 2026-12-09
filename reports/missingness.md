# Missingness and imputation

Modeling table (`data/derived/model_table.parquet`, built by `src/features.py`):
1,881 March listings labelled from June (training pair) and 4,378 June listings
labelled from September (test pair). The detailed sections describe the June
features; the March section at the end lists what differs in training.
Every number below is printed by `python src/audit_numbers.py`.


## Summary

| Variable | Missing | Mechanism | Remedy |
|---|---|---|---|
| Review-based columns (4) | 901–905 (20.6–20.7%) | Structural | Median + missing indicator |
| `price` | 685 (15.6%); 100% in March | MAR | Not used: empty in the training data |
| `bedrooms` | 1,261 (28.8%) | MAR | Median + missing indicator |
| `beds` | 929 (21.2%) | MAR | Median + missing indicator |
| `description` | 59 (1.3%) | Possibly MNAR | Empty text + missing indicator |
| `is_superhost` | 18 (0.4%) | Unknown | Most frequent value + missing indicator |

## Review-based columns

`review_scores_rating`, `reviews_per_month`, `days_since_last_review`, `days_since_first_review`

- **Why:** the 901 missing ratings are exactly the listings with no reviews when they were
  scraped. There is no rating because there is nothing to rate. The two `days_since_*`
  columns are missing for 905: the same 901 plus 4 listings whose only reviews are dated
  after the June 15 cutoff.
- **Mechanism:** structural, fully determined by an observed column.
- **Remedy:** median plus a missing indicator. The indicator works as a "has no reviews"
  flag and carries the information.

## `price`

- **Why:** listings without a price are much less bookable.
  - Open days in the next 90: 18% vs 59% for priced listings
  - Zero open days in the next year: 50% vs 0%
  - Reviews in the last 12 months: 1.0 vs 14.0

  Airbnb shows no nightly price when there are no bookable dates.
- **Mechanism:** MAR, explained by availability and recent activity, which we observe.
- **Remedy:** median plus a missing indicator. Dropping these rows would remove the least
  active listings, which are the ones our outcome is about.

## `bedrooms`

- **Why:** depends on room type, not on the listing's activity. 
  - Missing for 61% of private rooms vs 16% of entire homes
  - Missing for 0 listings in the September snapshot, so it is a change in the scrape format
  - Gone rate is similar with and without it: 7.6% vs 10.3%
- **Mechanism:** MAR, explained by room type and snapshot.
- **Remedy:** median plus a missing indicator; `room_type` and `accommodates` stay in the model.

## `beds`

- **Why:** same pattern as price.
  - Open days in the next 90: 33% vs 58%
  - Zero open days in the next year: 36% vs 0%
  - Reviews in the last 12 months: 2.3 vs 14.5
- **Mechanism:** MAR, explained by availability and activity.
- **Remedy:** median plus a missing indicator.

## `description`

- **Why:** listings with no description are gone far more often (54% vs 9%). Plausibly hosts
  who no longer maintain the listing, which we cannot observe directly.
- **Mechanism:** possibly MNAR.
- **Remedy:** treated as empty text (`description_words = 0`) plus a missing indicator, so the
  model can use the signal. Only 59 listings, so this conclusion is weak.

## `is_superhost`

- **Why:** missing for 18 listings, 56% of which are gone. Too few to say why.
- **Mechanism:** unknown, very small group.
- **Remedy:** most frequent value plus a missing indicator.

## March features (training pair)

The imputer is fit on the training pair, so March's gaps matter most. From
`src/audit_numbers.py`:

- **`price` is empty for all 1,881 March listings.** The training data has no price at all,
  so `price` cannot be a feature: an imputer fit on March would have nothing to learn from.
  Drop it from the model.
- **`bedrooms` has no gaps in March**, and neither in September: both code "no bedroom" as 0.
  The June gaps are a coding difference, not missing information: the same listings show
  0 bedrooms (475) or 1 bedroom (688) in September.
- **Review-based columns:** 118 missing (6.3%), again exactly the listings with no reviews.
- `beds` 3, `description` 23, `is_superhost` 20: small, same remedies as above.

## How this goes into the pipeline

- Imputation happens inside the scikit-learn `Pipeline`, e.g.
  `SimpleImputer(strategy="median", add_indicator=True)` for numeric columns, so medians
  are learned on the training snapshot pair only and then applied to the test pair.
- No imputed values are written to `model_table.parquet`: the table keeps the missing
  values, so the model code decides how to fill them.

## What we cannot rule out

MAR is an assumption we support with patterns we observe, not something the data can prove.
Price could also be missing for reasons that relate to the price itself (MNAR), for example 
hosts hiding an unattractive price. The missing indicators let the model use missingness as 
a signal either way, but the imputed values themselves should not be interpreted.
