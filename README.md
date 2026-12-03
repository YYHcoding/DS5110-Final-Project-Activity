# DS5110-Final-Project-Activity
Boston Airbnb Listing Activity Prediction — Fall 2026
## Question

Our project aims to predict which publicly observed Airbnb listings in Boston will disappear or become dormant by the next quarterly snapshot. Our target population consists of Boston listings observed in the June 15, 2026 baseline snapshot. We will construct a binary disappearance outcome by comparing the `id` column in `listings.csv.gz` between the June 15 and September 19, 2026 snapshots. Listings present in the baseline but absent from the later snapshot will be labeled as gone. Dormancy will be evaluated separately once a reproducible definition is established. Potential predictors include listing characteristics, host information, availability patterns, and historical review activity. We plan to use logistic regression with time-based validation. One important limitation is that a missing listing does not necessarily indicate permanent closure, since Inside Airbnb collects publicly visible data through web scraping.

## Data

- Source: [Inside Airbnb](https://insideairbnb.com/get-the-data/), Boston snapshots of 2026-06-15 and 2026-09-19, licensed under CC BY 4.0.
- Run `make data` to download the snapshot files into `data/raw/` and verify them against `MANIFEST.sha256`.
- Run `make audit` to build the SQLite database in `data/derived/` and run the validation checks. The findings are in the quality report: [reports/data_quality.md](reports/data_quality.md).
- Details are in the data card: [data/README.md](data/README.md).

## How to run

Requires Python 3.11+, `make` and `curl`.

    git clone https://github.com/YYHcoding/DS5110-Final-Project-Activity.git
    cd DS5110-Final-Project-Activity
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    make data    # download both snapshots and verify checksums
    make audit   # build data/derived/airbnb.sqlite, run validation checks and tests

`make audit` stops with an error message if any validation rule is broken.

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
- Yanhui Yang: - Yanhui Yang: Defined the listing disappearance outcome and documented what the data cannot answer; updated the limitations report with empirical findings, missingness analysis, temporal leakage risks, and modeling recommendations. Conducted a substantive review of the data audit implementation and identified issues that informed subsequent improvements. [PR #4](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/4), [PR #9](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/9) (commit `4437a83`), reviewed [PR #8](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/8), with follow-up fixes in [PR #10](https://github.com/YYHcoding/DS5110-Final-Project-Activity/pull/10).
- Christoph Dittrich: Added the tests to `make audit`, wrote the How to run section, ran the fresh-clone `make data` / `make audit` check. Reviewed and approved Niranjan and Yanhui's pull requests.


## AI use

- Niranjan: The data card content and the audit decisions are my own: what counts as a bad row, the schema rules, which checks to run, and what the findings mean for our question. I used Claude (Anthropic) for support: wording one line of the data card, running the fresh-clone `make data` test, and drafting help on my review comments and the data audit. I reviewed and revised everything.
- Christoph: I used Claude to help me brainstorm what an ideal file structure could look like for the repository. I also used Claude to help me correct a few minor errors that I encountered when writing the makefile. Finally, I used Claude to help guide me through generating MANIFEST.sha256. I read and verified everything that Claude helped me with. For Milestone 2, I used Claude to help me figure out why requirements.txt does not install in ds5110, and updated the file accordingly. 
- Yanhui: I used ChatGPT (OpenAI) to help organize and refine the Activity Track research question, clarify the outcome definitions and data limitations, and improve the wording and structure of my project documentation. I also used it to better understand the project requirements and GitHub collaboration workflow. I reviewed and revised the AI-assisted content before submitting my contributions and remain responsible for the final work.
