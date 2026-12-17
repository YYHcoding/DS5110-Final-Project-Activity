# Which Boston Airbnb listings disappear by the next snapshot?

DS 5110, Fall 2026, Team 3 (Activity track): Chris Dittrich, Niranjan Sawarkar, Yanhui Yang

## 1. Motivation

A platform wants to know which listings will disappear before the next quarter, so that someone can
follow up with those hosts first. We ask: **which Boston Airbnb listings seen in one Inside Airbnb
snapshot are gone from the next one?** The population is the publicly visible Boston listings in a
snapshot, not all short-term rentals in the city. The outcome `gone` is 1 if a listing's ID is
missing from the next snapshot. It does not prove that the listing closed.

Two things changed from the proposal. The proposal used June and September only; we added the March
2026 snapshot, so the model trains on March to June and is tested on June to September. The proposal
also mentioned dormant listings; we predict only `gone`, because just 0.2% of March listings were
dormant by June (8.5% of June listings by September), too few to learn from.

## 2. Data

We use three publicly available Boston Airbnb snapshots
from Inside Airbnb (CC BY 4.0), dated March 28, June 15,
and September 19, 2026, containing 1,881, 4,378, and
4,368 listings, respectively. The March-to-June pair
is used for model development, while the June-to-September
pair is used for temporal evaluation.

The primary outcome is whether a listing ID is absent
from the subsequent snapshot. Independent ID-membership
validation confirmed all 6,259 outcome labels with zero
mismatches. Disappearance rates are 7.12% in the build
pair and 9.55% in the test pair.

The data pipeline validates keys, removes orphan records,
standardizes data types, and constructs listing, host,
calendar, and historical review features. In June,
493 review records and 13,140 calendar records without
matching listings were excluded. Historical reviews
are restricted to the nominal snapshot date. Missing
numeric model inputs are handled through median
imputation and missingness indicators fitted within
the training pipeline. Price is entirely missing in
March, while bedrooms and beds are recorded inconsistently
across snapshots; these features are excluded.

Two major data limitations affect temporal generalization:

- **Coverage bias:** March is a partial scrape that
  disproportionately represents established listings.
  Of the June listings, 60.1% were not observed in March.
  These should not necessarily be interpreted as newly
  created listings.

- **Temporal leakage risk:** 846 June listings were
  scraped on July 6. Their listing, host, and calendar
  features may contain information unavailable on June 15.
  The on-time subset also includes June 16 observations.

Additional EDA identifies changes in review history.
The proportion of listings with no historical reviews
increased from 118 of 1,881 (6.27%) in March to
905 of 4,378 (20.67%) in June. Within this group,
the disappearance rate decreased from 27.97% to 13.92%.

After excluding flagged late-scrape records, listings
not observed in March still have a higher disappearance
rate than previously observed listings (11.16% versus
6.36%). These descriptive findings suggest limited
training representativeness and possible changes in
predictor-outcome relationships, but do not establish
causality.

Absence from a subsequent snapshot does not establish
permanent business closure. Further details are available
in the [data-quality report](data_quality.md),
[missingness report](missingness.md), and
[EDA report](eda.md).

## 3. Methods

**From raw files to model.** `make audit` loads the raw files into SQLite and checks them;
`make features` builds one row per listing and snapshot; `make model` fits logistic regression
and writes `results/metrics.json` and the figures. Each row uses features from one snapshot and
is labelled `gone` if the listing is missing from the next one. The baseline is the prototype
model; the improved model adds `log1p` on five skewed counts and an L2 strength `C` chosen from
{0.01, 0.1, 1}. Both use `class_weight="balanced"`, since only 7% of build listings leave.

**Missing values.** Inside the pipeline, fit on build rows only: numbers get the build median plus
a "was missing" flag; categories unseen in March become all zeros. Price (empty in March),
bedrooms and beds (coded differently in March) are left out.

**Validation.** We train on March to June and test once on June to September, as the model would
be used. Inside the build pair, 5-fold cross-validation keeps each host's listings in one fold,
because hosts often remove all their listings at once. Models are compared by PR-AUC, computed as
average precision (`average_precision_score`).

**Leakage.** A feature is used only if it is known on the snapshot date of its row.

| Feature | Known on the snapshot date? | Used |
|---|---|---|
| Room type, neighbourhood, guests, minimum nights, description length | Yes, listing facts | Yes |
| Availability (30, 365 days), share available and longest block in next 90 days | Yes, calendar | Yes |
| Review count, days since first and last review | Yes, recounted from reviews up to the snapshot | Yes |
| Superhost, host listing count | Yes, host facts | Yes |
| Reviews in last 12 months, reviews per month, rating | No, not cut at the snapshot | Leakage check only |
| Licence flag | Yes, but almost constant in March | Leakage check only |
| Price | Empty in March | No |

846 June rows were scraped on July 6, so their listing, host and calendar features may reflect
information after June 15. They only affect the test pair, so we also report results without them.

## 4. Results

All numbers come from `results/metrics.json`; all figures from `reports/figures/`.

**Threshold.** A listing is flagged at risk 0.668 or above: the riskiest 10% of build listings,
from the improved model's out-of-fold predictions. A short list is something a stakeholder can
follow up. The cost is recall: on the build pair it catches 49 of 134 leavers, with 140 false
alarms.


**Build pair (March to June)**, random guess 0.071:

| | Baseline | Improved |
|---|---|---|
| CV PR-AUC, mean (fold range) | 0.285 (0.157–0.408) | 0.307 (0.188–0.377) |
| Out-of-fold gain over random (95% interval) | 0.203 (0.104 to 0.320) | 0.222 (0.128 to 0.341) |
| ROC-AUC | 0.760 | 0.775 |
| At threshold: flagged / precision / recall | 12.8% / 0.21 / 0.37 | 10.0% / 0.26 / 0.37 |

Gain is out-of-fold PR-AUC minus the share gone. The interval comes from 1,000 bootstrap
resamples of hosts, not listings, because a host's listings leave together.

`C` was chosen on the same build folds that give the CV scores above, so the improved model's
build score (0.307) is slightly optimistic.

- The improved model is slightly better, so it is kept. The intervals overlap; this is a small
  gain, not a clear win.
- `C = 0.01` was best (CV 0.307, 0.303, 0.284 for 0.01, 0.1, 1). It is the edge of the grid; we
  did not extend the grid after seeing this.
- Leakage check: adding the four doubtful columns gives 0.304, no higher than without them.

![Build pair: precision-recall and ROC curves, out-of-fold](figures/final_build_curves.png)

*Out-of-fold curves on the build pair. Dotted lines are a random guess; dots mark the threshold.*

![Build pair: confusion matrices at the threshold](figures/final_build_confusion.png)

*At the threshold, the improved model flags 189 build listings; 49 of them left.*

## 5. Performance on New Data (September 2026)

The locked models were run once on the test pair (June features, September labels) from commit
`535dcb2f2c13443e067ae242134e9cce5511d080` (`git rev-parse HEAD`). No bug was found, so there is
one result. The baseline was already scored on this pair at the prototype stage; its numbers
here are the same, and no choice in this report used them. After the run, `src/model.py` changed only so that
`--build-only` writes to `results/metrics_build_only.json` and cannot overwrite the test metrics.

| Test rows | Listings | Gone | Gain, baseline (95%) | Gain, improved (95%) | Flagged, improved |
|---|---|---|---|---|---|
| All June | 4,378 | 9.5% | 0.005 (−0.009 to 0.023) | 0.020 (0.004 to 0.047) | 49.2% |
| Scraped on time | 3,532 | 8.8% | 0.031 (0.008 to 0.066) | 0.027 (0.006 to 0.073) | 41.0% |
| Also in March | 1,747 | 6.9% | 0.084 (0.035 to 0.181) | 0.078 (0.034 to 0.162) | 6.1% |
| Not observed in March | 2,631 | 11.3% | −0.017 (−0.031 to −0.001) | 0.000 (−0.016 to 0.027) | 77.8% |

On all June listings the improved model has PR-AUC 0.116 (random 0.095) and ROC-AUC 0.59; at the
threshold it flags 2,152 listings, of which 247 left (precision 0.12, recall 0.59).

![Test pair: precision-recall and ROC curves](figures/final_test_curves.png)

*Test pair. The curves stay close to a random guess.*

![Test pair: confusion matrices at the threshold](figures/final_test_confusion.png)

*The threshold flags about half of all June listings instead of 10%.*

**Did the finding hold?** Only partly.

- The improved model beats a random guess on all June listings, but barely: gain 0.020 against
  0.222 on the build pair.
- The improvement over the baseline does not hold in every group. It comes from listings not
  observed in March (−0.017 to 0.000); on on-time and also-in-March listings the two models are about the same.
- The model still works on listings like the ones it learned from: also-in-March gain 0.078,
  and the threshold flags 6.1% of them, close to the planned 10%.
- It does not work on listings not observed in March: gain 0.000, and 78% of them are flagged.

Additional EDA in Section 2 supports the hypothesis
that differences in population composition and review
history may contribute to limited temporal generalization.
Zero-review listings increased from 6.27% to 20.67%
of the observed population, while their disappearance
rate decreased from 27.97% to 13.92%. Differences between
previously observed and unobserved listings also persist
after excluding flagged late-scrape records. These
findings are consistent with distribution shift, but
do not establish the cause of the model's performance
decline. They are retrospective diagnostics and were
not used to retune the locked model.

## 6. Limits and failure modes

- **Where it fails: listings not observed in March.** They get high risk scores and no useful
  ranking. A user should not apply this model to listings with little history.
- **The threshold does not transfer.** It was set to flag 10% on March but flags 49% of June.
  Fixing it would need build data with the same mix of listings as the test data.
- **Few exits to learn from.** 134 exits from 70 hosts; fold scores range from 0.19 to 0.38.
- **"Gone" is not "closed".** A missing ID can mean a removed, paused, hidden or relisted
  listing, or one the scrape missed.
- **Late-scraped rows.** 846 June rows may describe July 6, not June 15. Without them the gain is similar
  (0.027), so they do not explain the drop.
- **No causal claims.** Features like few reviews or high availability go with leaving; this
  observational data cannot say they cause it.
- **Next step.** Train on the June pair (a full scrape, 418 exits) and test on a snapshot after
  September, so training and test cover the same kind of listings.

## 7. Contributions and AI use

**Christoph:** Delivery lead for the proposal and audit: repository skeleton, make data with checksums, and tests in make audit (#5, #11). Data lead for the prototype: added the
March snapshot, built the modelling table with the snapshot cutoff, and wrote the missingness analysis (#12, #15). Model lead for the final milestone: improved model, threshold, locked September test, and report sections 3–6 (#16). AI use: Claude helped draft code, report text and checks. I checked the outputs by rerunning the pipeline in the pinned environment, confirming that the baseline reproduced the prototype numbers, and checking every number in the report against results/metrics.json.

**Niranjan:** Data lead for the proposal and audit: data card, SQLite schema, load script, validation
checks and quality report (#1, #8, #10). Model lead for the prototype: baseline logistic regression and
model report (#13). Delivery lead for the final milestone: website, `make site`, `make report`, report
section 1 and the README (#18). Reviewed #4, #5, #7, #9, #11, #12, #14, #17 and #19. AI use: Claude
supported drafting the code, the website text and my report sections. To check the work, I had Claude rebuild
the pipeline from the raw files with the pinned versions. It gave the same `results/metrics.json`, and
the website takes its numbers from that file.

**Yanhui Yang:** Delivery lead for Milestone 3:
integrated the reproducible pipeline and exploratory
analysis ([PR #14](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/14)).
Data lead for Milestone 4: reviewed the final model,
feature construction, evaluation metrics, and leakage
risks ([PR #16](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/16));
independently validated all 6,259 disappearance labels,
extended EDA, generated an additional visualization,
updated the data-quality documentation, and integrated
the final checks into the reproducible pipeline
([PR #17](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/17)).
I also completed Section 2 and updated the interpretation
in Section 5. AI use: ChatGPT assisted with code drafting,
methodological review, statistical interpretation,
and documentation. I executed the scripts locally
and verified the reported statistics against the
modeling table and SQLite database.
