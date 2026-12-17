"""Analyze the included VAHAN snapshot. Run from any working directory."""

from pathlib import Path
import json

import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import pandas as pd


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
STATES = {
    "MH": "Maharashtra",
    "KA": "Karnataka",
    "TN": "Tamil Nadu",
    "GJ": "Gujarat",
}
YEARS = (2023, 2024, 2025)
METRICS = ["electric_registrations", "electric_share", "electric_yoy"]
WEIGHTS = {
    "balanced": (0.40, 0.35, 0.25),
    "volume_first": (0.60, 0.25, 0.15),
    "adoption_first": (0.25, 0.55, 0.20),
}
COLORS = {
    "Maharashtra": "#215EBA",
    "Karnataka": "#067962",
    "Tamil Nadu": "#9B4C12",
    "Gujarat": "#794AB5",
}


def load_registrations(path):
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for query in snapshot["queries"]:
        for row in query["response"]:
            count = row["registeredVehicleCount"]
            if type(count) is not int or count < 0:
                raise ValueError(f"Invalid count in source response: {row}")
            rows.append((query["state_code"], row["year"], query["series"], count))

    counts = pd.DataFrame(rows, columns=["state_code", "year", "series", "count"])
    expected = pd.MultiIndex.from_product(
        [STATES, YEARS, ["electric_registrations", "all_registrations"]],
        names=["state_code", "year", "series"],
    )
    observed = counts.set_index(expected.names).index
    if observed.has_duplicates or set(observed) != set(expected):
        raise ValueError("The snapshot must contain one row for each state, year, and series.")

    wide = counts.pivot(index=["state_code", "year"], columns="series", values="count")
    wide = wide.reset_index().sort_values(["state_code", "year"])
    wide.columns.name = None
    if (wide["all_registrations"] <= 0).any() or (
        wide["electric_registrations"] > wide["all_registrations"]
    ).any():
        raise ValueError("Every denominator must be positive and at least as large as its numerator.")

    wide["state"] = wide["state_code"].map(STATES)
    wide["electric_share"] = wide["electric_registrations"] / wide["all_registrations"]
    groups = wide.groupby("state_code")
    wide["electric_yoy"] = groups["electric_registrations"].pct_change()
    wide["share_change_pp"] = groups["electric_share"].diff() * 100
    if wide["electric_yoy"].isin([float("inf"), -float("inf")]).any():
        raise ValueError("Growth is undefined when prior-year electric registrations are zero.")
    return wide[["state_code", "state", "year", "electric_registrations", "all_registrations",
                 "electric_share", "electric_yoy", "share_change_pp"]]


def score_markets(registrations):
    latest = registrations.loc[registrations["year"].eq(max(YEARS))].copy()
    minimum = latest[METRICS].min()
    span = latest[METRICS].max() - minimum
    scaled = (latest[METRICS] - minimum).div(span.where(span.ne(0))).fillna(0.5)
    for name, weights in WEIGHTS.items():
        score = scaled.mul(weights, axis="columns").sum(axis=1) * 100
        latest[f"{name}_score"] = score
        latest[f"{name}_rank"] = score.rank(method="min", ascending=False).astype(int)
    return latest.sort_values(["balanced_rank", "state"]).reset_index(drop=True)


def render_preview(registrations, shortlist, path):
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "text.color": "#10213D",
        "axes.labelcolor": "#43546C",
        "xtick.color": "#43546C",
        "ytick.color": "#43546C",
    })
    fig, (trend, ranking) = plt.subplots(1, 2, figsize=(12.8, 6.5), width_ratios=[1.05, 1])
    fig.patch.set_facecolor("#F4F7FC")
    fig.subplots_adjust(left=0.085, right=0.94, bottom=0.24, top=0.71, wspace=0.40)
    fig.text(0.08, 0.90, "Where should an electric two-wheeler retailer pilot next?",
             fontsize=20, weight="bold")
    fig.text(0.08, 0.845, "Four Indian states  /  VAHAN registrations  /  Calendar years 2023–2025",
             fontsize=11, color="#43546C")

    trend.set_title("Electric share of two-wheeler registrations", loc="left", pad=14, weight="bold")
    for state, group in registrations.groupby("state"):
        trend.plot(group["year"], group["electric_share"], color=COLORS[state],
                   marker="o", linewidth=2, label=state)
    trend.set_xticks(YEARS)
    trend.yaxis.set_major_formatter(PercentFormatter(1))
    trend.set_ylim(bottom=0)
    trend.grid(axis="y", color="#DFE7F3")
    trend.legend(loc="upper left", bbox_to_anchor=(0, -0.10), frameon=False, ncols=2, fontsize=8)

    ranking.set_title("2025 market screening score", loc="left", pad=14, weight="bold")
    ordered = shortlist.iloc[::-1]
    bars = ranking.barh(ordered["state"], ordered["balanced_score"],
                        color=ordered["state"].map(COLORS), height=0.55)
    ranking.bar_label(bars, fmt="%.1f", padding=5, color="#10213D", fontsize=10)
    ranking.set_xlim(0, 105)
    ranking.set_xticks([0, 25, 50, 75, 100])
    ranking.grid(axis="x", color="#DFE7F3")
    for axis in (trend, ranking):
        axis.set_facecolor("#F4F7FC")
        axis.set_axisbelow(True)
        axis.tick_params(length=0)
        axis.spines[["top", "right", "bottom", "left"]].set_visible(False)

    fig.text(0.08, 0.075, "Score weights  40% electric volume  /  35% electric share  /  25% electric growth",
             fontsize=9, color="#43546C")
    fig.text(0.08, 0.045, "Source: Ministry of Road Transport & Highways, VAHAN Public Dashboard.",
             fontsize=8, color="#43546C")
    fig.savefig(path, dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    registrations = load_registrations(DATA / "vahan_source.json")
    shortlist = score_markets(registrations)
    registrations.to_csv(DATA / "registrations.csv", index=False, float_format="%.10f")
    shortlist.to_csv(DATA / "market_shortlist.csv", index=False, float_format="%.10f")
    render_preview(registrations, shortlist, ROOT / "dashboard_preview.png")
    print(shortlist[["state", "electric_registrations", "electric_share", "electric_yoy",
                     "balanced_rank", "volume_first_rank", "adoption_first_rank"]].to_string(index=False))


if __name__ == "__main__":
    main()
