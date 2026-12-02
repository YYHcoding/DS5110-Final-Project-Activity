# Activity Track — Data Audit: Outcome Definitions and Limitations

**Milestone:** 2 — Data Audit  
**Lead:** Yanhui Yang (Model Lead)  
**Data source:** Inside Airbnb, Boston  
**Frozen snapshots:** 2026-06-15 and 2026-09-19  
**Supporting evidence:** `reports/data_quality.md` (PR #8)

## 1. Outcome Definitions

**Gone:** A listing is classified as `gone = 1` when its listing ID appears in the June snapshot but is absent from the September snapshot. Otherwise, `gone = 0`.

The data audit establishes the following outcome distribution:

| Outcome | Count |
|---|---:|
| Baseline listings | 4,378 |
| Listings present in both snapshots | 3,960 |
| Listings absent from September | 418 |
| Newly observed September listings | 408 |
| Observed disappearance rate | 9.55% |

The prediction population consists of the 4,378 baseline listings. Newly observed September listings are excluded from this population.

**Dormant:** A listing remains observable but shows limited evidence of recent activity. A reproducible operational definition must be established before constructing this label. Missing reviews or zero calendar availability alone are insufficient to establish dormancy.

**Combined outcome:** Disappearance will remain the primary measurable outcome unless a defensible dormancy criterion can be established and validated.

## 2. What This Data Cannot Answer

### 2.1 Disappearance Does Not Prove Business Closure

A listing absent from the subsequent snapshot may have been temporarily hidden, removed, relisted under another ID, or missed during collection.

The audit identifies 133 June listings and 132 September listings sharing a host, name, latitude, and longitude with another listing. Seven persistent listing IDs also changed host IDs between snapshots.

Consequently, listing IDs do not necessarily correspond to unique physical properties. The observed disappearance of 418 listing IDs cannot establish that 418 properties permanently stopped operating.

### 2.2 Review Activity Is Not a Direct Measure of Occupancy

Not all guests leave reviews, and review dates do not necessarily correspond to stay dates.

The September snapshot contains 300 review IDs appearing under multiple listings, affecting 1,186 review rows. Review-based activity measures may therefore contain duplicated information.

Additionally, 901 June listings and 789 September listings have no reviews. Their missing review scores and review dates are structural rather than ordinary missing measurements.

Review activity cannot independently establish occupancy, revenue, or dormancy.

### 2.3 Calendar Availability Does Not Reveal Actual Bookings

Unavailable dates may represent reservations, owner-imposed blocks, or other restrictions.

The audit identifies 39 September listings whose `availability_365` differs from the corresponding calendar records, and seven listings with 366 calendar days rather than 365.

Calendar availability should therefore be interpreted as an imperfect activity indicator rather than a direct measure of bookings or occupancy.

The calendar files also contain no price column, preventing analysis of daily price changes.

### 2.4 Snapshot Coverage and Representativeness

The dataset represents publicly observable Airbnb listings rather than the entire Boston short-term rental market.

The June snapshot contains 493 orphan review rows associated with 23 unobserved listings and 13,140 orphan calendar rows associated with 36 unobserved listings.

These inconsistencies demonstrate that coverage can differ across files. Findings should be restricted to the observed listing population and should not automatically be generalized to all rental properties.

### 2.5 Temporal Data Leakage

The nominal June 15 snapshot includes records collected after that date.

Specifically:

- 2,904 listings have a `last_scraped` date of June 16.
- 846 listings (19.3%) have a `last_scraped` date of July 6.
- 44 June listings have a `last_review` date after June 15.
- 81 loaded June reviews are dated after June 15.

Filtering individual reviews by date is necessary but insufficient to guarantee leakage-free predictors, because listing-level attributes may also reflect information collected after the nominal cutoff.

Before model training, the team must establish a defensible prediction cutoff and verify feature availability. If June 15 is retained, post-cutoff listing attributes must be excluded or reconstructed from valid historical information where possible.

September information must be used only to construct outcomes, not predictive features.

### 2.6 Missingness and Selection Bias

Price is missing for 685 June listings (15.65%) and 882 September listings (20.19%).

In June, all 341 listings with zero annual availability have missing prices, compared with 8.5% of listings with positive availability.

Price missingness is therefore associated with observed listing characteristics, making a missing-completely-at-random assumption implausible. However, the precise missingness mechanism cannot be established from these data alone.

Dropping listings with missing prices could introduce selection bias. Missingness indicators and training-only imputation should be considered.

Cross-snapshot measurement consistency is also limited: bedrooms are missing for 28.8% of June listings, while September contains no missing bedroom values but 529 recorded zeros. Bathrooms are entirely missing in September.

These differences may reflect changes in data collection or encoding rather than genuine changes in property characteristics.

### 2.7 Non-Independence of Observations

Multiple listings may belong to the same host or represent the same physical property. Shared reviews and potentially duplicated properties further weaken the assumption that listing observations are independent.

Host-grouped validation should be considered to reduce overlap between training and validation samples.

### 2.8 Limited Temporal Generalization

The two frozen snapshots provide only one observed transition period.

Although internal validation can estimate performance within this cohort, the available data cannot independently establish predictive performance in future quarters.

A genuine out-of-time evaluation requires additional historical or subsequent snapshots. Any internal validation results must be distinguished from temporal generalization.

### 2.9 Prediction Does Not Establish Causation

A logistic regression model may identify associations between listing characteristics and subsequent disappearance.

It cannot establish that these characteristics cause listings to leave Airbnb, nor can it identify the actual business, regulatory, or personal reasons behind disappearance.

## 3. Implications for the Modeling Strategy

- Use listing IDs to construct the observed disappearance label.
- Retain disappearance as the primary outcome until dormancy is operationally defined.
- Establish a defensible prediction cutoff and verify feature availability.
- Exclude September information from the predictor matrix.
- Preserve informative missingness where appropriate and fit imputation procedures using training data only.
- Consider host-grouped internal validation to account for related listings.
- Report precision, recall, PR-AUC, and an explicitly justified decision threshold.
- Compare model performance against a simple baseline. Predicting every listing as persistent would achieve approximately 90.45% accuracy while identifying no disappeared listings.
- Distinguish internal validation from genuine out-of-time evaluation.
- Interpret predictions as risks of observed listing-ID disappearance, not verified business closure.

## 4. Outstanding Decisions

Before the prototype milestone, the team must confirm:

1. The prediction cutoff and treatment of post-cutoff listing attributes.
2. Whether a reproducible dormancy definition is feasible.
3. The final predictor set and missing-value treatment.
4. The internal validation strategy and feasibility of obtaining additional snapshots for temporal evaluation.
5. The evaluation metrics and decision-threshold selection procedure.

These decisions must be documented before model training.
