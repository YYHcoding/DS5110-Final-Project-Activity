"""Build the project website in docs/ from results/metrics.json.

The page text is in src/site_template.html. Every $name in it is filled in here, so the
model numbers on the site always match the results. The review history percentages are typed
into the template; they come from reports/eda.md (section 8).

Usage:
    python src/build_site.py
"""
import json
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")  # draw figures to a file; no window needed
import matplotlib.pyplot as plt

METRICS = Path("results/metrics.json")
TEMPLATE = Path("src/site_template.html")
PAGE = Path("docs/index.html")
FIGURE = Path("docs/figures/site_finding.png")


def draw_figure(seen, unseen):
    """Share gone by September: all listings next to flagged listings, for both groups."""
    all_bars = [seen["gone_rate"] * 100, unseen["gone_rate"] * 100]
    flagged_bars = [seen["precision"] * 100, unseen["precision"] * 100]  # precision = share of flagged that left

    fig, ax = plt.subplots(figsize=(8, 4.5))
    left = ax.bar([-0.19, 0.81], all_bars, width=0.36, color="#8a99a6", label="All listings in the group")
    right = ax.bar([0.19, 1.19], flagged_bars, width=0.36, color="#257de0", label="Listings the model flagged")
    ax.bar_label(left, fmt="%.0f%%", padding=3, fontsize=13)
    ax.bar_label(right, fmt="%.0f%%", padding=3, fontsize=13)

    ax.set_xticks([0, 1], [f"Also seen in March\n({seen['n']:,} listings)",
                           f"Not seen in March\n({unseen['n']:,} listings)"], fontsize=12)
    ax.set_yticks([])
    ax.set_ylim(0, 25)
    ax.set_title("Share of June listings gone by September", loc="left", fontsize=14)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=11, loc="upper right")

    FIGURE.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURE, dpi=150)
    plt.close(fig)
    print(f"Saved {FIGURE}")


def main():
    metrics = json.loads(METRICS.read_text())
    if "test" not in metrics:
        raise SystemExit(f"{METRICS} has no test results. Run `make model` first.")
    test = metrics["test"]["improved"]
    seen, unseen = test["also_in_march"], test["new_since_march"]

    draw_figure(seen, unseen)

    numbers = {
        "n_all": f"{test['all']['n']:,}",
        "n_late": test["all"]["n"] - test["on_time"]["n"],  # June listings collected on July 6
        "gone_all": f"{test['all']['gone_rate']:.0%}",
        "seen_gone": f"{seen['gone_rate']:.0%}",
        "seen_flagged": f"{seen['precision']:.0%}",
        "lift": f"{seen['precision'] / seen['gone_rate']:.0f}",
        "seen_found": seen["confusion"]["tp"],
        "seen_leavers": seen["confusion"]["tp"] + seen["confusion"]["fn"],
        "unseen_gone": f"{unseen['gone_rate']:.0%}",
        "unseen_flagged": f"{unseen['precision']:.0%}",
        "unseen_flagged_rate": f"{unseen['flagged_rate']:.0%}",
    }
    # substitute() stops with an error if the template uses a name that is not in numbers.
    PAGE.write_text(Template(TEMPLATE.read_text()).substitute(numbers))
    print(f"Wrote {PAGE}")


if __name__ == "__main__":
    main()
