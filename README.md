# DS5110-Final-Project-Activity
Boston Airbnb Listing Activity Prediction — Fall 2026
## Question

Our project aims to predict which publicly observed Airbnb listings in Boston will disappear or become dormant by the next quarterly snapshot. Our target population consists of Boston listings observed in the June 15, 2026 baseline snapshot. We will construct a binary disappearance outcome by comparing the `id` column in `listings.csv.gz` between the June 15 and September 19, 2026 snapshots. Listings present in the baseline but absent from the later snapshot will be labeled as gone. Dormancy will be evaluated separately once a reproducible definition is established. Potential predictors include listing characteristics, host information, availability patterns, and historical review activity. We plan to use logistic regression with time-based validation. One important limitation is that a missing listing does not necessarily indicate permanent closure, since Inside Airbnb collects publicly visible data through web scraping.

## Data

- Source: [Inside Airbnb](https://insideairbnb.com/get-the-data/), Boston snapshots of 2026-03-28, 2026-06-15 and 2026-09-19, licensed under CC BY 4.0.
- Run `make data` to download the snapshot files into `data/raw/` and verify them against `MANIFEST.sha256`.
- Run `make audit` to build the SQLite database in `data/derived/` and run the validation checks. The findings are in the quality report: [reports/data_quality.md](reports/data_quality.md).
- Details are in the data card: [data/README.md](data/README.md).

## How to run

The pipeline was tested using Python 3.12
on macOS (Apple Silicon). Requires Python, make, curl,
and either sha256sum or shasum.

    git clone https://github.com/YYHcoding/DS5110-Final-Project-Activity.git
    cd DS5110-Final-Project-Activity
    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    make all PYTHON=python

The complete pipeline runs the following stages sequentially:

| Command | Purpose |
|---|---|
| `make data` | Download three snapshots and verify checksums |
| `make audit` | Build SQLite, validate data, and run unit tests |
| `make features` | Generate the modeling table |
| `make eda` | Generate exploratory figures and statistics |
| `make model` | Train the baseline and improved models, test them on June to September, write `results/metrics.json` |
| `make site` | Build the website in `docs/` from `results/metrics.json` |
| `make report` | Build `reports/final_report.pdf` from `reports/final_report.md` |

Each stage can also be run individually in the same order.

The pipeline stops if a stage fails.

### Final finding

Website: https://yyhcoding.github.io/DS5110-Final-Project-Activity/

Full report: [reports/final_report.pdf](reports/final_report.pdf)

The improved model is only slightly better than a random guess on all 4,378 June listings:
average precision 0.116 against 0.095, a gain of 0.020 (95% interval 0.004 to 0.047).

- **June listings also seen in March:** the gain is 0.078 (0.034 to 0.162). Of the 106 listings
  flagged, 20% were gone by September, against 7% of the whole group.
- **June listings not seen in March:** the gain is 0.000 (-0.016 to 0.027), so the flags do not help.

Details and limits are in the [final report](reports/final_report.md).

### Milestone 3 reports

- [Data quality](reports/data_quality.md)
- [Missingness analysis](reports/missingness.md)
- [Exploratory data analysis](reports/eda.md)
- [Baseline model](reports/model_prototype.md)
- [Activity track limitations](reports/activity_limits.md)

### Preliminary finding

The March training snapshot contains 1,881 listings,
while the June holdout contains 4,378 listings.

Approximately 60.1% of June listings were not observed
in March. These listings have substantially fewer
reviews and different missingness patterns.

The main logistic regression model achieves average
precision of 0.285 in March grouped cross-validation,
but only 0.100 on the full June holdout, compared with
a random-ranking baseline of 0.095.

Performance is stronger for previously observed listings
and for the on-time subset. Snapshot coverage, missingness,
and scrape timing are important limitations when
interpreting temporal generalization.

## Team

Roles — Proposal to Data Audit (Nov 16–23, 2026)

| Team member | Role | Responsibilities |
|---|---|---|
| Yanhui Yang (YYHcoding) | Model Lead | Research question, outcome definition, and data limitations |
| Christoph Dittrich | Delivery Lead | Repository setup, Makefile, dependencies, and reproducibility |
| Niranjan | Data Lead | Data Card, snapshot documentation, provenance, and data quality |

Contributions — Milestone 1: Proposal

- Yanhui Yang: Drafted the Activity Track research question and proposed outcome definition; reviewed the Data Card. [PR #3](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/3)
- Niranjan: Prepared the Data Card covering sources, snapshots, licensing, files, limitations, and checksums; tested `make data` from a fresh clone and reviewed the repository skeleton. [PR #1](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/1)
- Christoph Dittrich: Set up the repository skeleton, the Makefile with `make data`, pinned requirements, `.gitignore`, `MANIFEST.sha256`, and the data release. [PR #5](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/5)


Roles — Data Audit: same as for the proposal (Model: Yanhui, Delivery: Christoph, Data: Niranjan).

Contributions — Milestone 2: Data Audit

- Niranjan: Designed the SQLite schema and wrote the load script, the validation checks in `make audit` with their tests, and the data quality report; fixed the points from Yanhui's review and reviewed the limits section. [PR #8](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/8), [PR #10](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/10), reviewed [PR #9](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/9)
- Yanhui Yang: Defined the listing disappearance outcome and documented what the data cannot answer; updated the limitations report with empirical findings, missingness analysis, temporal leakage risks, and modeling recommendations. Conducted a substantive review of the data audit implementation and identified issues that informed subsequent improvements. [PR #4](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/4), [PR #9](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/9) (commit `4437a83`), reviewed [PR #8](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/8), with follow-up fixes in [PR #10](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/10).
- Christoph Dittrich: Added the tests to `make audit`, wrote the How to run section, ran the fresh-clone `make data` / `make audit` check. Reviewed and approved Niranjan and Yanhui's pull requests.


Roles — Milestone 3: Prototype review

| Team member | Role |
|---|---|
| Yanhui Yang | Delivery Lead |
| Christoph Dittrich | Data Lead |
| Niranjan | Model Lead |

Contributions — Milestone 3: Prototype review

- Christoph Dittrich (Data Lead): Added the March 2026 snapshot (2026-03-28) so the Activity track has a time-based split (train March → June, test June → September), extending `make data`, the load script, the validation checks (6 → 9 files), the data card, `MANIFEST.sha256` and the `data-v1` release without changing the existing files. Built the modeling table (`src/features.py`): labels from consecutive snapshots, the June 15 cutoff rule for review features and a `late_scrape` flag, calendar features in SQL with window functions (`sql/calendar_features.sql`), and row-count checks on every join. Compared how March is coded against June and September (partial scrape, empty `price`, `bedrooms` and `source` coding) and wrote the missingness argument (`reports/missingness.md`), with `src/audit_numbers.py` reproducing every number cited. 
- Niranjan (Model Lead): Wrote the prototype model (`src/model.py`): logistic regression predicting `gone`, trained on the March pair and tested once on the June pair, with a host-grouped check inside March and all preparation inside one pipeline. Wrote the model report (`reports/model_prototype.md`): validation scheme, leakage checks and results, scored with and without the 846 late rows. [PR #13](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/13), reviewed [PR #12](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/12)


- Yanhui Yang (Delivery Lead): Reproduced the data and model pipeline from a fresh clone using Python 3.12, verified all 12 raw-file checksums, passed all 13 data validation checks and 7 unit tests, and reproduced the baseline model results. Extended the Makefile with sequential `make all`, `make eda`, and `make model` targets. Developed the exploratory analysis script (`src/eda.py`), five reproducible figures, and the EDA report (`reports/eda.md`) examining snapshot coverage, class imbalance, missingness shift, feature distributions, and cohort differences. Reviewed and approved the model prototype, providing feedback on temporal leakage, evaluation metrics, and interpretation of model scores. Updated the reproducibility instructions and project documentation. Reviewed [PR #13](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/13).

Roles — Milestone 4: Final

| Team member | Role |
|---|---|
| Niranjan | Delivery Lead |
| Yanhui Yang | Data Lead |
| Christoph Dittrich | Model Lead |

Contributions — Milestone 4: Final

- Niranjan (Delivery Lead): Built the website (`src/build_site.py`, `docs/`) and the PDF report (`src/build_report.py`), added `make site` and `make report` to `make all`, wrote section 1 of the final report and updated this README ([PR #18](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/18)). Reviewed [PR #17](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/17) and [PR #19](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/19).
- Yanhui Yang (Data Lead): Validated all 6,259 disappearance labels, extended the EDA with review history and scrape timing (`src/final_data_checks.py`), updated the data quality report and added the checks to `make eda` ([PR #17](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/17)). Wrote section 2 of the final report and updated the interpretation in section 5 ([PR #19](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/19)). Reviewed [PR #16](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/16) and [PR #18](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/18).
- Christoph Dittrich (Model Lead): Built the improved model, set the threshold, ran the locked September test and wrote sections 3 to 6 of the final report ([PR #16](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/16)).

## AI use

- Niranjan: The data card content and the audit decisions are my own: what counts as a bad row, the schema rules, which checks to run, and what the findings mean for our question. I used Claude (Anthropic) for support: wording one line of the data card, running the fresh-clone `make data` test, and drafting help on my review comments and the data audit. I reviewed and revised everything. For Milestone 3 I used Claude to help draft the model script, the model report and my review comments. I ran, checked and revised everything myself. For Milestone 4 Claude supported drafting the website, the scripts behind `make site` and `make report`, my report sections and the README updates.
- Christoph: I used Claude to help me brainstorm what an ideal file structure could look like for the repository. I also used Claude to help me correct a few minor errors that I encountered when writing the makefile. Finally, I used Claude to help guide me through generating MANIFEST.sha256. I read and verified everything that Claude helped me with. For Milestone 2, I used Claude to help me figure out why requirements.txt does not install in ds5110, and updated the file accordingly. 

For milestone 3 I used Claude to help me draft the initial structure of audit_numbers.py just to understand what we would need to include here. I made additions/changes/edits where neccessary and checked everything for understanding and accuracy. I also used Claude to help me draft the intial function structure/skeleton of features.py. Finally, I used Claude to generate an intial version of the missingness.md file/report based on the numbers that we get when audit_numbers.py is run. I double checked all the data/explanations for completeness and accuracy and made additions/edits where neccessary.

For milestone 4 I used Claude to help me draft the final and improved version of model.py based on what we discussed in the prototype review. I made additions/changes/edits where neccessary and checked everything for understanding and accuracy. I also used Claude to generate the intial version of the final report (final_report.md). I checked all the data and explanations for completeness and accuracy and made additions/edits where neccessary.


- Yanhui: I used ChatGPT (OpenAI) to help organize and refine the Activity Track research question, clarify the outcome definitions and data limitations, and improve the wording and structure of my project documentation. I also used it to better understand the project requirements and GitHub collaboration workflow. I reviewed and revised the AI-assisted content before submitting my contributions and remain responsible for the final work.


For Milestone 3, I used ChatGPT (OpenAI) to assist with
reviewing the model prototype, drafting the Makefile
integration, generating the initial EDA script, interpreting
the resulting statistics, and drafting the EDA report and
README updates. I executed the data, validation, feature,
model, and EDA stages locally and checked their outputs.
I remain responsible for reviewing the implementation,
verifying the findings, and explaining the submitted work.

For Milestone 4, ChatGPT assisted with code drafting, methodological review, statistical
interpretation, and documentation. I executed the scripts locally and verified the reported
statistics against the modeling table and SQLite database.
