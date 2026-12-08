#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib"]
# ///
"""Compare the models' accuracy over all k across png-by<m> and svg-by<m>.

The experiments are png-by<m> and svg-by<m>, the walk cut into pieces of m steps each (1, 2, 4 or 8), drawn as PNG images
or given as SVG source, set beside png-0-shot and svg-0-shot, in which the
whole walk, all k steps of it, is drawn as one diagram. Those go on to
k = 2048, but are cut down to the walks of k up to 64, the longest cut
into pieces, so that their column is of the same walks as m = 1's. They
are all scored the same way, by the code of 03-reb-svg-by.py, a question
never answered counting as wrong, and a model named in 01-reb-analyse.py's
EXCLUDED is left out.

The figure has a row per model and a cell per experiment, shaded by the
model's accuracy over all k there and carrying the correct answers over
the answers there are, hatched if any are missing, as in the heatmaps of
01-reb-analyse.py. The PNG experiments are at the left and the SVG ones at
the right, each in order of m and then the whole walk, set apart by a
gap. A model not run on an
experiment has an empty cell there. The model with the highest mean
accuracy over the cells it has is at the top, so that one not run on PNG
is not ranked down for it.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import pandas as pd

# The scoring is shared with 03-reb-svg-by.py, and the colours with
# 01-reb-analyse.py by way of it, neither name being one Python can import
# by.
_spec = importlib.util.spec_from_file_location(
    "svg_by", Path(__file__).resolve().parent / "03-reb-svg-by.py"
)
svg_by = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(svg_by)

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

RAW = svg_by.RAW
FIGURES = svg_by.FIGURES
INK = svg_by.INK
MUTED = svg_by.MUTED
SURFACE = svg_by.SURFACE
EXCLUDED = svg_by.analyse.EXCLUDED
FORMS = {"PNG": "png", "SVG": "svg"}
# The column label of each experiment, by the suffix to its form's name.
PIECES = {"-by1": "1", "-by2": "2", "-by4": "4", "-by8": "8", "-0-shot": "k"}
# The longest walk cut into pieces, beyond which the whole walks are left out.
LONGEST = 64
# The height in inches of a row, squashed for the figure to take less of the
# page, and the inches allowed besides for the labels above and below it.
ROW = 0.17
MARGIN = 0.8
GAP = 0.4


def plot(results: dict[str, dict[str, pd.DataFrame]], path: Path) -> None:
    """Draw a row per model and a cell per experiment, of its score over all k."""
    accuracy = pd.DataFrame(
        {
            # An experiment with no answers at all is left blank, as one
            # not run.
            name: {
                m: t["correct"].sum() / t["asked"].sum()
                if t["answered"].sum() > 0
                else float("nan")
                for m, t in tables.items()
            }
            for name, tables in results.items()
        }
    )
    # Reversed, the first row being drawn at the bottom.
    accuracy = accuracy.loc[accuracy.mean(axis=1).sort_values().index]
    accuracy = accuracy[list(results)]
    models = list(accuracy.index)

    # Each form's columns side by side, the forms a gap apart.
    left = {}
    label = {}
    for n, prefix in enumerate(FORMS.values()):
        for i, (suffix, text) in enumerate(PIECES.items()):
            left[prefix + suffix] = n * (len(PIECES) + GAP) + i
            label[prefix + suffix] = text

    figure, axes = plt.subplots(
        figsize=(8, ROW * len(models) + MARGIN),
        facecolor=SURFACE,
        layout="constrained",
    )
    axes.set_facecolor(SURFACE)
    inset = 0.015 / ROW
    for name in accuracy.columns:
        x = left[name]
        mesh = axes.pcolormesh(
            [x, x + 1],
            range(len(models) + 1),
            accuracy[[name]].to_numpy(),
            cmap="Blues",
            vmin=0,
            vmax=1,
            edgecolors=SURFACE,
            linewidth=2,
        )
        for row, model in enumerate(models):
            value = accuracy.loc[model, name]
            if pd.isna(value):
                continue
            table = results[name][model]
            dark = value > 0.7
            complete = (table["answered"] == table["asked"]).all()
            if not complete:
                axes.add_patch(
                    # Inset, to keep the gap between cells.
                    Rectangle(
                        (x + 0.025, row + inset),
                        0.95,
                        1 - 2 * inset,
                        fill=False,
                        hatch="////",
                        edgecolor=SURFACE if dark else MUTED,
                        linewidth=0,
                    )
                )
            axes.text(
                x + 0.5,
                row + 0.5,
                f"{table['correct'].sum()}/{table['answered'].sum()}",
                ha="center",
                va="center",
                fontsize=7,
                color=INK if not complete or not dark else SURFACE,
                # A hatched cell is backed, for its score to read on it.
                bbox=None
                if complete
                else dict(facecolor=SURFACE, edgecolor="none", pad=1),
            )

    # Each form named over the middle of its columns.
    for n, form in enumerate(FORMS):
        axes.text(
            n * (len(PIECES) + GAP) + len(PIECES) / 2,
            len(models) + 0.2,
            form,
            ha="center",
            va="bottom",
            fontsize=10,
            color=INK,
        )
    axes.set_xticks([left[name] + 0.5 for name in accuracy.columns])
    axes.set_xticklabels([label[name] for name in accuracy.columns])
    axes.set_xlabel("Steps of the walk per diagram", color=MUTED)
    axes.set_xlim(0, max(left.values()) + 1)
    axes.set_ylim(0, len(models))
    axes.set_yticks([i + 0.5 for i in range(len(models))])
    axes.tick_params(colors=MUTED, length=0)
    axes.set_yticklabels(models, color=INK)
    for side in axes.spines.values():
        side.set_visible(False)

    bar = figure.colorbar(
        mesh,
        ax=axes,
        fraction=0.04,
        pad=0.02,
        aspect=5.4 * ROW * len(models),
    )
    bar.set_label("Accuracy over all k", color=MUTED)
    bar.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1])
    bar.ax.tick_params(colors=MUTED, length=0)
    bar.outline.set_visible(False)

    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0],
        description="Compare models' accuracy across png-by<m> and svg-by<m>, "
        "and the whole walk.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=FIGURES / "score-heatmap-by.pdf",
        help="where to write the figure",
    )
    args = parser.parse_args(argv[1:])

    results = {}
    for prefix in FORMS.values():
        for suffix in PIECES:
            name = prefix + suffix
            if not (RAW / name / "questions.jsonl").is_file():
                print(f"No questions.jsonl under {RAW / name}", file=sys.stderr)
                return 1
            results[name] = {
                m: t[t.index <= LONGEST]
                for m, t in svg_by.experiment(name).items()
                if not m.startswith(EXCLUDED)
            }

    accuracy = pd.DataFrame(
        {
            name: {m: t["correct"].sum() / t["asked"].sum() for m, t in tables.items()}
            for name, tables in results.items()
        }
    )
    print(accuracy.round(2).to_string())

    if not any(results.values()):
        print("No finished runs to plot", file=sys.stderr)
        return 1
    plot(results, args.output)
    print(f"Plot: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
