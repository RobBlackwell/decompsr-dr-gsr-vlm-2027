#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib"]
# ///
"""Set each model's accuracy against what it cost, experiment by experiment.

A dot is drawn for each model in each of the five experiments that give
the whole walk in one form -- the DecompSR stories, the cardinal-direction
stories, and the walk drawn as PNG, ASCII art and SVG -- at what that model
cost to answer the experiment's 110 questions, across, and its accuracy over
them, up. The dot is coloured by the experiment and shaped by the model, so
that a model's five dots can be followed. Costs run from a few cents to tens
of dollars, so they are drawn on a log scale. The models that are most cost
effective lie to the upper left.

Accuracy is scored as by 01-reb-analyse.py, an unanswered question counted
wrong, and cost is taken from 10-reb-costs.py. fm, being run on the device,
cost nothing and is left out, as are the agentic runs.

Written to reports/figures/cost-accuracy.pdf.
"""

import argparse
import importlib.util
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
import pandas as pd


def load(name: str, filename: str):
    """Load one of the numbered scripts, whose names Python cannot import."""
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parent / filename
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The scoring and colours come from 01-reb-analyse.py, and the costs from
# 10-reb-costs.py.
analyse = load("analyse", "01-reb-analyse.py")
reb_costs = load("reb_costs", "10-reb-costs.py")

OUT = analyse.FIGURES / "cost-accuracy.pdf"

# The experiments drawn, by what the legend calls them, in the order their
# colours are given from the palette.
FORMS = {
    "decompsr-0-shot-shuffled": "DecompSR",
    "cardinal-0-shot-shuffled": "Cardinal",
    "ascii-0-shot": "ASCII",
    "svg-0-shot": "SVG",
    "png-0-shot": "PNG",
}

# The shapes models are given, in the order of their names; no star, as a
# star is drawn much smaller than the rest at the same size.
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "h"]

# The lowest accuracy shown. Every score is well above it, and a scatter,
# unlike a bar, need not start from 0.
FLOOR = 0.6


def points() -> pd.DataFrame:
    """Return each model's accuracy and cost in each experiment drawn."""
    rows = []
    for name in FORMS:
        for model, table in analyse.experiment(name).items():
            rows.append(
                {
                    "experiment": name,
                    "label": model,
                    "accuracy": table["correct"].sum() / table["asked"].sum(),
                }
            )
    accuracy = pd.DataFrame(rows)
    priced = reb_costs.costs()
    priced = priced[~priced["agentic"]][["experiment", "label", "total_cost"]]
    # The inner join drops fm, which costs.py was never asked to price.
    return accuracy.merge(priced, on=["experiment", "label"])


def plot(df: pd.DataFrame, path: Path) -> None:
    """Draw accuracy against cost, a dot per model and experiment."""
    models = sorted(df["label"].unique())
    marker = dict(zip(models, MARKERS))
    colour = dict(zip(FORMS, analyse.PALETTE))

    figure, axes = plt.subplots(figsize=(7, 4.2), facecolor=analyse.SURFACE)
    axes.set_facecolor(analyse.SURFACE)
    for row in df.itertuples():
        axes.scatter(
            row.total_cost,
            row.accuracy,
            marker=marker[row.label],
            s=46,
            color=colour[row.experiment],
            edgecolors=analyse.SURFACE,
            linewidths=1,
            zorder=3,
        )

    axes.set_xscale("log")
    axes.xaxis.set_major_formatter(
        FuncFormatter(lambda x, _: f"${x:g}")
    )
    axes.set_ylim(FLOOR, 1.02)
    axes.set_xlabel("Cost of the experiment's 110 questions (US$, log scale)",
                    color=analyse.MUTED)
    axes.set_ylabel("Accuracy", color=analyse.MUTED)
    axes.grid(True, which="major", color="#e4e3df", linewidth=0.6, zorder=0)
    axes.tick_params(colors=analyse.MUTED, labelsize=8)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color("#b9b8b3")

    forms = axes.legend(
        handles=[
            Line2D([], [], linestyle="", marker="o", markersize=7,
                   color=colour[name], label=label)
            for name, label in FORMS.items()
        ],
        title="Experiment",
        loc="upper left",
        bbox_to_anchor=(1.01, 1),
        frameon=False,
        fontsize=8,
        title_fontsize=8,
        alignment="left",
    )
    axes.add_artist(forms)
    axes.legend(
        handles=[
            Line2D([], [], linestyle="", marker=marker[model], markersize=7,
                   color=analyse.MUTED, label=model)
            for model in models
        ],
        title="Model",
        loc="lower left",
        bbox_to_anchor=(1.01, 0),
        frameon=False,
        fontsize=8,
        title_fontsize=8,
        alignment="left",
    )

    figure.tight_layout()
    figure.savefig(path, dpi=150, facecolor=analyse.SURFACE)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    df = points()
    print(
        df.sort_values(["experiment", "total_cost"])
        .round({"accuracy": 3, "total_cost": 2})
        .to_string(index=False)
    )
    plot(df, args.out)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
