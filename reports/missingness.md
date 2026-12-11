# Missingness and imputation

Modeling table (`data/derived/model_table.parquet`, built by `src/features.py`):
1,881 March listings labelled from June (training pair) and 4,378 June listings
labelled from September (test pair). The detailed sections describe the June
features; the March section at the end lists what differs in training.
Every number below is printed by `python src/audit_numbers.py`, except the `minimum_nights`
share (printed by `python src/eda.py`) and the indicator columns, which come from the
fitted pipeline in `src/model.py`.


## Summary

| Variable | Missing | Mechanism | Remedy (as in `src/model.py`) |
|---|---|---|---|
| Review-based columns (4) | 901–905 (20.6–20.7%) | Structural | Median + missing indicator |
| `price` | 685 (15.6%); 100% in March | MAR | Not used: empty in the training data |
| `bedrooms` | 1,261 (28.8%) | Coding difference, not missing information | Not used |
| `beds` | 929 (21.2%) | MAR | Not used: coded inconsistently between snapshots |
| `description` | 59 (1.3%) | Possibly MNAR | Counted as 0 words in `description_words` (no separate indicator) |
| `is_superhost` | 18 (0.4%) | Unknown | Median (the more common value) + missing indicator |
| `minimum_nights` | 0 in June; 4 in March | Too few to tell | Median + missing indicator |

## Review-based columns

`review_scores_rating`, `reviews_per_month`, `days_since_last_review`, `days_since_first_review`

- **Why:** the 901 missing ratings are exactly the listings with no reviews when they were
  scraped. There is no rating because there is nothing to rate. The two `days_since_*`
  columns are missing for 905: the same 901 plus 4 listings whose only reviews are dated
  after the June 15 cutoff.
- **Mechanism:** structural, fully determined by an observed column.
- **Remedy:** median plus a missing indicator. The indicator works as a "has no reviews"
  flag and carries the information. The two `days_since_*` columns are in the main model;
  `review_scores_rating` and `reviews_per_month` are only in the "doubtful" feature set,
  because they are not cut at the snapshot date.

## `price`

- **Why:** listings without a price are much less bookable.
  - Open days in the next 90: 18% vs 59% for priced listings
  - Zero open days in the next year: 50% vs 0%
  - Reviews in the last 12 months: 1.0 vs 14.0

  Airbnb shows no nightly price when there are no bookable dates.
- **Mechanism:** MAR, explained by availability and recent activity, which we observe.
- **Remedy:** not used in the model, because `price` is empty for every March listing (see
  the March section), so the training data has nothing to learn from. The pattern above still
  matters: dropping June rows without a price would remove the least active listings, which
  are the ones our outcome is about.

## `bedrooms`

- **Why:** depends on room type, not on the listing's activity.
  - Missing for 61% of private rooms vs 16% of entire homes
  - Missing for 0 listings in March and September, which record 0 bedrooms for small units
    (258 and 529 listings) where June has only 2 zeros
  - The same June listings show 0 (475) or 1 (688) bedrooms in September
  - Gone rate is similar with and without it: 7.6% vs 10.3%
- **Mechanism:** a coding difference, not missing information: June leaves the value empty
  for small units (mostly private rooms) that March and September record as 0 or
  1 bedroom.
- **Remedy:** not used in the model, because the same value would mean different things in
  March and June. `room_type` and `accommodates` stay in the model and carry the size signal.

## `beds`

- **Why:** same pattern as price.
  - Open days in the next 90: 33% vs 58%
  - Zero open days in the next year: 36% vs 0%
  - Reviews in the last 12 months: 2.3 vs 14.5
- **Mechanism:** MAR, explained by availability and activity.
- **Remedy:** not used in the model, because beds is coded inconsistently between snapshots
  (3 gaps in March against 929 in June).

## `description`

- **Why:** listings with no description are gone far more often (54% vs 9%). Plausibly hosts
  who no longer maintain the listing, which we cannot observe directly.
- **Mechanism:** possibly MNAR.
- **Remedy:** `src/features.py` treats a missing description as empty text, so
  `description_words` is 0 and the model's text feature has no gap to fill. There is no
  separate indicator: a missing and an empty description both count as 0 words. Only 59
  listings, so this conclusion is weak.

## `is_superhost`

- **Why:** missing for 18 listings, 56% of which are gone. Too few to say why.
- **Mechanism:** unknown, very small group.
- **Remedy:** median plus a missing indicator. For a 0/1 column the median is the more common
  value (1 in March), and the indicator lets the model treat these listings differently.

## `minimum_nights`

- **Why:** missing for 4 March listings (0.2%) and none in June. Too few to test a pattern.
- **Remedy:** median plus a missing indicator. The imputer adds an indicator for every column
  with gaps in the training data, so this one gets one too.

## March features (training pair)

The imputer is fit on the training pair, so March's gaps matter most. From
`src/audit_numbers.py`:

- **`price` is empty for all 1,881 March listings.** The training data has no price at all,
  so `price` cannot be a feature: an imputer fit on March would have nothing to learn from.
  Drop it from the model.
- **`bedrooms` has no gaps in March**, and neither in September: both record a value where
  June leaves it empty. The June gaps are a coding difference, not missing information: the
  same listings show 0 bedrooms (475) or 1 bedroom (688) in September.
- **Review-based columns:** 118 missing (6.3%), again exactly the listings with no reviews.
- `beds` 3, `description` 23, `is_superhost` 20: small, same remedies as above.

## How this goes into the pipeline

- Imputation happens inside the scikit-learn `Pipeline`, e.g.
  `SimpleImputer(strategy="median", add_indicator=True)` for numeric columns, so medians
  are learned on the training snapshot pair only and then applied to the test pair.
- No imputed values are written to `model_table.parquet`: the table keeps the missing
  values, so the model code decides how to fill them.
- `add_indicator=True` only adds indicators for columns with gaps in the training data. In
  the main model that is 4 columns: `minimum_nights`, both `days_since_*` columns and
  `is_superhost`. Every column with gaps in June is among them, so no June gap is filled
  without being flagged.
- During the March cross-validation, `cross_val_score` refits the whole pipeline, imputer
  included, on the training part of each fold, so the held-out fold never shapes the medians.

## What we cannot rule out

MAR is an assumption we support with patterns we observe, not something the data can prove.
Price could also be missing for reasons that relate to the price itself (MNAR), for example 
hosts hiding an unattractive price. The missing indicators let the model use missingness as 
a signal either way, but the imputed values themselves should not be interpreted.
