"""Final model: which listings disappear before the next snapshot?

Trains on the build pair (March features, labelled from June) and evaluates once on the test pair
(June features, labelled from September). All features come from the earlier snapshot.

Usage:
    python src/model.py               # build evaluation, then the locked test evaluation
    python src/model.py --build-only  # build evaluation only, written to results/metrics_build_only.json
"""

import json
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw figures to a file; no window needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, precision_recall_curve,
                             precision_score, recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

TABLE = Path("data/derived/model_table.parquet")
TRAIN_SNAPSHOT = "2026-03-28"
TEST_SNAPSHOT = "2026-06-15"
TARGET = "gone"
FIGURES = Path("reports/figures")
METRICS = Path("results/metrics.json")
SEED = 0        # one fixed seed for the folds and the bootstrap
N_BOOT = 1000   # bootstrap resamples

# Decision threshold rule: flag the riskiest 10% of the build listings.
# The cut-off is the 90th percentile of the improved model's out-of-fold build predictions,
# fixed on the build pair and applied unchanged to the test pair.
FLAG_SHARE = 0.10

C_GRID = [0.01, 0.1, 1.0]  # L2 regularization strengths for the improved model, chosen by build CV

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
# Long-tailed counts that get log1p in the improved model.
SKEWED = ["minimum_nights", "number_of_reviews", "days_since_last_review", "days_since_first_review",
          "host_n_listings"]

# Not cleanly cut at the snapshot date, or nearly constant in March.
# Used only in a build leakage check, never in the test.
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
    print(f"Build ({TRAIN_SNAPSHOT}): {len(train):,} listings, {train[TARGET].mean():.1%} gone")
    return train, test


def make_model(num_cols, log_skewed=False, C=1.0):
    """Logistic regression with all preprocessing inside one pipeline.
    log_skewed=False, C=1.0 is the prototype baseline."""
    skewed = [c for c in SKEWED if c in num_cols] if log_skewed else []
    plain = [c for c in num_cols if c not in skewed]
    numeric = lambda *first: make_pipeline(*first, SimpleImputer(strategy="median", add_indicator=True),
                                           StandardScaler())
    parts = [("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORIES), ("num", numeric(), plain)]
    if skewed:
        parts.append(("log", numeric(FunctionTransformer(np.log1p)), skewed))
    # class_weight="balanced" makes each leaver count about 13 times as much in training.
    return make_pipeline(ColumnTransformer(parts),
                         LogisticRegression(class_weight="balanced", C=C, max_iter=1000))


def cv_folds():
    return StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)


def build_cv(model, train, num_cols):
    """PR-AUC on each of the 5 host-grouped folds of the build pair."""
    return cross_val_score(model, train[CATEGORIES + num_cols], train[TARGET], cv=cv_folds(),
                           groups=train["host_id"], scoring="average_precision")


def out_of_fold(model, train, num_cols):
    """Each build listing's predicted risk from the fold in which it was held out."""
    return cross_val_predict(model, train[CATEGORIES + num_cols], train[TARGET], cv=cv_folds(),
                             groups=train["host_id"], method="predict_proba")[:, 1]


def bootstrap_gain(y, probs, hosts):
    """95% interval for PR-AUC minus the gone rate, resampling whole hosts with replacement."""
    rng = np.random.default_rng(SEED)
    y, hosts = np.asarray(y), np.asarray(hosts)
    rows_of = [np.flatnonzero(hosts == h) for h in np.unique(hosts)]  # row positions of each host
    gains = []
    for _ in range(N_BOOT):
        picked = rng.integers(len(rows_of), size=len(rows_of))  # draw as many hosts as there are
        idx = np.concatenate([rows_of[i] for i in picked])
        gains.append(average_precision_score(y[idx], probs[idx]) - y[idx].mean())
    return [round(float(v), 3) for v in np.percentile(gains, [2.5, 97.5])]


def scores(y, probs, hosts, threshold):
    """All reported numbers for one set of predictions."""
    y = np.asarray(y)
    flagged = probs >= threshold
    pr_auc = average_precision_score(y, probs)
    tn, fp, fn, tp = confusion_matrix(y, flagged, labels=[0, 1]).ravel()
    return {
        "n": int(len(y)),
        "gone_rate": round(float(y.mean()), 3),
        "pr_auc": round(float(pr_auc), 3),
        "gain": round(float(pr_auc - y.mean()), 3),        # PR-AUC minus a random guess
        "gain_95": bootstrap_gain(y, probs, hosts),         # host-level bootstrap interval
        "roc_auc": round(float(roc_auc_score(y, probs)), 3),
        "flagged_rate": round(float(flagged.mean()), 3),
        "precision": round(float(precision_score(y, flagged, zero_division=0)), 3),
        "recall": round(float(recall_score(y, flagged, zero_division=0)), 3),
        "confusion": {"tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)},
    }


def plot_curves(curves, threshold, title, name):
    """Precision-recall (left) and ROC (right) curves, threshold marked with a dot."""
    fig, (pr, roc) = plt.subplots(1, 2, figsize=(11, 4.5))
    colors = {"Baseline": "#8a99a6", "Improved": "#257de0"}
    for label, (y, probs) in curves.items():
        y = np.asarray(y)
        precision, recall, cut = precision_recall_curve(y, probs)
        pr.plot(recall, precision, color=colors[label], linewidth=2, label=label)
        at = np.argmin(np.abs(cut - threshold))
        pr.plot(recall[at], precision[at], "o", color=colors[label], markersize=8, markeredgecolor="white")
        fpr, tpr, roc_cut = roc_curve(y, probs)
        roc.plot(fpr, tpr, color=colors[label], linewidth=2,
                 label=f"{label} (ROC-AUC {roc_auc_score(y, probs):.2f})")
        at = np.argmin(np.abs(roc_cut - threshold))
        roc.plot(fpr[at], tpr[at], "o", color=colors[label], markersize=8, markeredgecolor="white")
    pr.axhline(np.mean(y), color="black", linestyle=":", linewidth=1, label=f"Random guess ({np.mean(y):.3f})")
    roc.plot([0, 1], [0, 1], color="black", linestyle=":", linewidth=1, label="Random guess (0.50)")
    pr.set(xlabel="Recall: share of leavers found", ylabel="Precision: share of flagged that left",
           title="Precision-recall", xlim=(0, 1), ylim=(0, 0.6))
    roc.set(xlabel="False positive rate: share of stayers flagged", ylabel="True positive rate: share of leavers found",
            title="ROC", xlim=(0, 1), ylim=(0, 1))
    for ax in (pr, roc):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.25)
        ax.legend(frameon=False, fontsize=8)
    fig.suptitle(f"{title} (dots: threshold {threshold:.3f})")
    save(fig, name)


def plot_confusion(results, title, name):
    """Confusion matrices at the threshold, one per model."""
    fig, axes = plt.subplots(1, len(results), figsize=(4.2 * len(results), 3.8))
    for ax, (label, r) in zip(np.atleast_1d(axes), results.items()):
        c = r["confusion"]
        precision, recall = c["tp"] / (c["tp"] + c["fp"]), c["tp"] / (c["tp"] + c["fn"])  # from counts, not rounded values
        cells = np.array([[c["tn"], c["fp"]], [c["fn"], c["tp"]]])
        ax.imshow(cells, cmap="Blues")
        for (i, j), v in np.ndenumerate(cells):
            ax.text(j, i, f"{v:,}", ha="center", va="center", fontsize=13,
                    color="white" if v > cells.max() / 2 else "black")
        ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Not flagged", "Flagged"],
               yticklabels=["Stayed", "Gone"], title=f"{label.capitalize()}: precision {precision:.2f}, recall {recall:.2f}")
        ax.title.set_fontsize(9)
    fig.suptitle(title)
    save(fig, name)


def save(fig, name):
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURES / name, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {FIGURES / name}")


def commit_hash():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def main():
    build_only = "--build-only" in sys.argv
    train, test = load_splits()
    metrics = {"commit": commit_hash(), "build": {}}

    # 1. Choose C for the improved model on the build pair only.
    grid = {C: float(build_cv(make_model(NUMBERS, True, C), train, NUMBERS).mean()) for C in C_GRID}
    best_C = max(grid, key=grid.get)
    print("\nImproved model, build CV PR-AUC by C:", {c: round(v, 3) for c, v in grid.items()}, "-> C =", best_C)

    models = {"Baseline": make_model(NUMBERS), "Improved": make_model(NUMBERS, True, best_C)}

    # 2. Build evaluation: host-grouped CV and out-of-fold predictions.
    oof = {label: out_of_fold(m, train, NUMBERS) for label, m in models.items()}
    threshold = float(np.quantile(oof["Improved"], 1 - FLAG_SHARE))
    print(f"Threshold (flag riskiest {FLAG_SHARE:.0%} of build listings): {threshold:.3f}")

    print(f"\nBuild pair, host-grouped 5-fold CV (random guess = {train[TARGET].mean():.3f}):")
    for label, m in models.items():
        folds = build_cv(m, train, NUMBERS)
        s = scores(train[TARGET], oof[label], train["host_id"], threshold)
        s["cv_pr_auc_folds"] = [round(float(v), 3) for v in folds]
        s["cv_pr_auc_mean"] = round(float(folds.mean()), 3)
        metrics["build"][label.lower()] = s
        print(f"  {label:<9} CV PR-AUC {folds.mean():.3f} (folds {folds.min():.3f}-{folds.max():.3f}) | "
              f"out-of-fold gain {s['gain']} {s['gain_95']} | ROC-AUC {s['roc_auc']} | "
              f"precision {s['precision']} recall {s['recall']} flagged {s['flagged_rate']}")

    # Leakage check: does adding the doubtful columns raise the build score?
    doubtful = build_cv(make_model(NUMBERS + DOUBTFUL, True, best_C), train, NUMBERS + DOUBTFUL).mean()
    print(f"  Leakage check: improved + doubtful columns, CV PR-AUC {doubtful:.3f}")

    metrics.update({"improved_C": best_C, "C_grid_cv_pr_auc": {str(c): round(v, 3) for c, v in grid.items()},
                    "threshold": round(threshold, 4), "flag_share": FLAG_SHARE,
                    "leakage_check_cv_pr_auc_with_doubtful": round(float(doubtful), 3)})
    plot_curves({k: (train[TARGET], v) for k, v in oof.items()}, threshold,
                "Build pair (March to June), out-of-fold", "final_build_curves.png")
    plot_confusion(metrics["build"], "Build pair, out-of-fold, at the threshold", "final_build_confusion.png")

    # 3. The locked test evaluation (June features, September labels), run once.
    if not build_only:
        fitted = {label: m.fit(train[CATEGORIES + NUMBERS], train[TARGET]) for label, m in models.items()}
        seen = test["id"].isin(train["id"])
        groups = {"all": test, "on_time": test[test["late_scrape"] == 0],
                  "also_in_march": test[seen], "new_since_march": test[~seen]}
        metrics["test"] = {}
        for label, m in fitted.items():
            metrics["test"][label.lower()] = {}
            for g, rows in groups.items():
                probs = m.predict_proba(rows[CATEGORIES + NUMBERS])[:, 1]
                metrics["test"][label.lower()][g] = scores(rows[TARGET], probs, rows["host_id"], threshold)
        print("\nTest pair (June to September), locked models:")
        print(pd.DataFrame({(lbl, g): {k: v for k, v in s.items() if k != "confusion"}
                            for lbl, d in metrics["test"].items() for g, s in d.items()}).T.to_string())
        curves = {label: (test[TARGET], m.predict_proba(test[CATEGORIES + NUMBERS])[:, 1])
                  for label, m in fitted.items()}
        plot_curves(curves, threshold, "Test pair (June to September)", "final_test_curves.png")
        plot_confusion({k: v["all"] for k, v in metrics["test"].items()},
                       "Test pair, all June listings, at the threshold", "final_test_confusion.png")

    out = METRICS.with_name("metrics_build_only.json") if build_only else METRICS  # never overwrite the test run
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=2))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
