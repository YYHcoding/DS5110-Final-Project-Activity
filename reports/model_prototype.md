# Prototype model

Every figure here comes from `python src/model.py`, run on
`data/derived/model_table.parquet` (built with `make features`).

## 1. Question

If we look at a listing on one snapshot date, can we tell whether it will be
**gone** by the next snapshot around three months later? This is just about
predicting who disappears. We are not trying to say why they leave.

**Who this applies to:** Boston listings that Inside Airbnb's scrape found on the
snapshot day. Listings that Airbnb hides or removes before a scrape never show
up in the files, so we cannot say anything about them.

## 2. Validation scheme

| | Features from | Answers from | Listings | Gone |
|---|---|---|---|---|
| Training pair | 2026-03-28 | 2026-06-15 | 1,881 | 134 (7.1%) |
| Test pair | 2026-06-15 | 2026-09-19 | 4,378 | 418 (9.5%) |

- **Time split, not random.** We train on March-to-June and test once on
  June-to-September. That matches how you would actually use it: learn from an
  earlier snapshot to predict the next one.
- **Strict snapshot cutoff.** All features come from the first date in each
  pair, with review counts and dates cut off on that day. The second date only
  tells us which listings were gone.
- **Grouped cross-validation in March.** Inside the March training set we run
  5-fold CV, keeping all of a host's listings in the same fold. Those 134 exits
  belong to only 70 hosts, and hosts often pull all their listings at once, so
  a random split would leak the same host across both sides.
- **No tuning.** Logistic regression runs with its default settings. Nothing
  was tweaked after seeing the June numbers.
- **How we score it.** Guessing "nobody leaves" is 90.5% accurate and completely
  useless, so we skip accuracy. Instead we look at PR-AUC (where a random guess
  equals the share that left), precision, recall, and how many listings get
  flagged at the 0.5 cutoff, along with `precision_top10`: how many actually left
  in the riskiest 10% of listings.
- **Decision threshold: 0.5.** A listing is flagged when its predicted chance of
  leaving is 0.5 or more. Because leavers and stayers count equally in training
  (`class_weight="balanced"`), 0.5 is the even point. It was fixed before
  scoring June and not moved afterwards.
- **Intervals.** For each group of test rows we report the gain: PR-AUC minus
  the share that left (what a random guess scores). The 95% interval comes from
  1,000 bootstrap resamples with a fixed seed. We resample whole hosts, not
  single listings, because a host's listings tend to leave together.

## 3. Features

| Group | Columns | Reason |
|---|---|---|
| Used | Room type, neighbourhood, guests, minimum nights, description length, 30- and 365-day availability, share available and longest blocked stretch in the next 90 days, review count, days since first and last review, superhost, host listing count | Known on the snapshot day |
| Left out | Price | Empty in every March row |
| Left out | Bedrooms, beds | Coded differently in March and June |
| Scored both ways | Reviews in last 12 months, reviews per month, rating | Pulled from the scrape date, not cut at the snapshot |
| Scored both ways | Licence flag | Barely varies in March (only 28 rows have no licence) |

All prep lives in one pipeline fit only on March: missing numbers get filled
with the March median plus a flag saying they were missing, numbers are scaled,
and categories are one-hot encoded (anything unseen in March becomes all zeros).
Because exits are rare, `class_weight="balanced"` makes each leaver count about
13 times as much during training.

## 4. Results

Inside March (host-grouped folds, random guess 0.071), PR-AUC averages **0.285**,
ranging from 0.157 to 0.408 across individual folds. With the doubtful columns
added, it is 0.282.

On the June test set (main features):

| Test rows | Listings | Gone | Flagged | PR-AUC | Precision | Recall | Top 10% |
|---|---|---|---|---|---|---|---|
| All June | 4,378 | 9.5% | 53.8% | 0.100 | 0.115 | 0.651 | 5.3% |
| Without the 846 late rows | 3,532 | 8.8% | 46.1% | 0.119 | 0.122 | 0.635 | 14.1% |
| Also in March | 1,747 | 6.9% | 18.5% | 0.153 | 0.124 | 0.333 | 16.6% |
| New since March | 2,631 | 11.3% | 77.3% | 0.096 | 0.114 | 0.779 | 5.3% |

Adding the doubtful columns gives PR-AUCs of 0.100, 0.131, 0.156, and 0.096 on
those same rows.

Gain over a random guess (PR-AUC minus the share gone), main features:

| Test rows | Gain | 95% interval |
|---|---|---|
| All June | 0.005 | -0.009 to 0.023 |
| Without the 846 late rows | 0.031 | 0.008 to 0.066 |
| Also in March | 0.084 | 0.035 to 0.181 |
| New since March | -0.017 | -0.031 to -0.001 |

![Precision-recall curve on the June test pair](figures/pr_curve.png)

The figure shows the precision-recall curve for all June listings and for the
June listings that were also in March. The dotted lines are what a random guess
scores, and the dots mark the 0.5 threshold. The vertical axis stops at 0.5; the
first few points at the far left jump higher but rest on a handful of listings.

## 5. What it means

**Preliminary finding:** on all June listings the model's gain over a random
guess is 0.005, with a 95% interval from -0.009 to 0.023. The interval includes
zero, so on June as a whole we cannot tell the model apart from guessing. For
June listings that were also in March the gain is 0.084 (0.035 to 0.181), which
is clearly above zero.

- **The model does not carry over to June as a whole.** Test PR-AUC is 0.100
  against a 0.095 random baseline. Going only by the March CV score (0.285)
  would have been misleading; the time split shows it doesn't hold up.
- **It works on listings like the ones it saw in training.** For June listings
  that were already in March, the top 10% riskiest listings leave over twice as
  often as average (16.6% vs 6.9%).
- **It falls apart on new listings.** March was an incomplete scrape made up of
  older, busier listings. On listings that appeared after March, the model flags
  77% of them and its riskiest 10% actually leave less often than average. High
  recall there just comes from flagging almost everything.
- **The doubtful columns make almost no difference**, so the main conclusion
  stands either way.

## 6. Leakage checks

| Risk | What we did |
|---|---|
| Reviews written after the snapshot | Counted reviews from the reviews table up to the snapshot date, dropping 81 later June reviews |
| 846 June rows scraped on July 6 | Their calendar and availability numbers reflect July 6 and can't be fixed, so we report scores with and without them |
| Columns not cut at the snapshot | Kept out of the main model and only checked alongside it |
| Prep steps peeking at test rows | Imputation, scaling, and encoding are inside the pipeline and fit on March only |
| Same host in train and validation | March CV folds are grouped by host |
| Tuning on test results | No tuning was done |

## 7. Limits and next steps

- With only 134 exits from 70 hosts in March, there isn't much signal to learn
  from, and CV scores bounce around a lot.
- The March listings aren't a good match for the full June set.
- "Gone" just means missing from the next scrape, which mixes permanent exits
  with paused or hidden listings.
- **Possible next step (if the team agrees and we get a snapshot after
  September):** train the final model on the June pair (a full scrape with 418
  exits) and test it on that later snapshot so training and test cover the same
  kind of listings.
