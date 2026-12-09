"""Baseline churn model: which listings disappear before the next snapshot?

Trains on the March snapshot (labeled from June) and evaluates on June
(labeled from September). All features come from the earlier snapshot.
"""

from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TABLE = Path("data/derived/model_table.parquet")
TRAIN_SNAPSHOT = "2026-03-28"
TEST_SNAPSHOT = "2026-06-15"
TARGET = "gone"

CATEGORIES = ["room_type", "neighbourhood"]
NUMBERS = [
    # Listing basics
    "accommodates",
    "minimum_nights",
    "description_words",
    # Calendar / availability
    "availability_30",
    "availability_365",
    "share_available_90d",
    "longest_blocked_90d",
    # Review history
    "number_of_reviews",
    "days_since_last_review",
    "days_since_first_review",
    # Host
    "is_superhost",
    "host_n_listings",
]

# Not cleanly cut at the snapshot date, or nearly constant in March.
# Evaluated separately to see how much lift comes from potential leakage.
DOUBTFUL = [
    "number_of_reviews_ltm",
    "reviews_per_month",
    "review_scores_rating",
    "has_license",
]

# Excluded intentionally: price (missing in all of March), bedrooms and beds (coded inconsistently).


def load_splits():
    """Read the modeling table and split it by snapshot, not at random."""
    table = pd.read_parquet(TABLE)
    train = table[table["snapshot"] == TRAIN_SNAPSHOT]
    test = table[table["snapshot"] == TEST_SNAPSHOT]

    print(f"Train ({TRAIN_SNAPSHOT}): {len(train):,} listings, {train[TARGET].mean():.1%} gone")
    print(f"Test  ({TEST_SNAPSHOT}): {len(test):,} listings, {test[TARGET].mean():.1%} gone")
    return train, test


def make_model(num_cols):
    """Logistic regression with all preprocessing inside one pipeline."""
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORIES),
        ("num", make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            StandardScaler(),
        ), num_cols),
    ])
    # class_weight="balanced" makes each leaver count about 13 times as much in training.
    # That pushes predicted chances up, so many listings pass 0.5 (see flagged_rate).
    return make_pipeline(prep, LogisticRegression(class_weight="balanced", max_iter=1000))


def march_cv_pr_auc(train, num_cols):
    """5-fold CV inside March, keeping all listings from the same host together."""
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=0)
    scores = cross_val_score(
        make_model(num_cols),
        train[CATEGORIES + num_cols],
        train[TARGET],
        cv=cv,
        groups=train["host_id"],
        scoring="average_precision",
    )
    return scores


def evaluate(model, rows, num_cols, split_name):
    """Score one test subset; random-guess PR-AUC equals gone_rate."""
    y = rows[TARGET]
    X = rows[CATEGORIES + num_cols]
    probs = model.predict_proba(X)[:, 1]
    flagged = model.predict(X)
    top10 = probs >= pd.Series(probs).quantile(0.9)  # the 10% of listings with the highest risk

    return {
        "split": split_name,
        "n": len(rows),
        "gone_rate": round(y.mean(), 3),
        "flagged_rate": round(flagged.mean(), 3),
        "pr_auc": round(average_precision_score(y, probs), 3),
        "precision": round(precision_score(y, flagged, zero_division=0), 3),
        "recall": round(recall_score(y, flagged, zero_division=0), 3),
        "precision_top10": round(y[top10].mean(), 3),
    }


def main():
    train, test = load_splits()
    on_time_test = test[test["late_scrape"] == 0]
    seen_in_march = test["id"].isin(train["id"])
    test_subsets = [
        ("all June", test),
        ("June on-time", on_time_test),
        ("June, also in March", test[seen_in_march]),
        ("June, new since March", test[~seen_in_march]),
    ]

    feature_sets = [
        ("main", NUMBERS),
        ("main + doubtful", NUMBERS + DOUBTFUL),
    ]

    print(f"\nMarch CV (host-grouped, random baseline = {train[TARGET].mean():.3f}):")
    for label, num_cols in feature_sets:
        scores = march_cv_pr_auc(train, num_cols)
        print(f"  {label:<16} PR-AUC = {scores.mean():.3f} (folds: {scores.min():.3f} to {scores.max():.3f})")

    rows_out = []
    for label, num_cols in feature_sets:
        model = make_model(num_cols).fit(train[CATEGORIES + num_cols], train[TARGET])
        for split_name, subset in test_subsets:
            rows_out.append({"features": label} | evaluate(model, subset, num_cols, split_name))

    print("\nJune holdout (naive 'nobody leaves' baseline: precision 0, recall 0, PR-AUC = gone_rate)")
    print(pd.DataFrame(rows_out).to_string(index=False))


if __name__ == "__main__":
    main()
