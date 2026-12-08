#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib"]
# ///
"""Compare the models' scores across experiments, hop count by hop count.

Each experiment is a prompt set under data/raw -- by default
cardinal-0-shot-shuffled, decompsr-0-shot-shuffled, ascii-0-shot,
svg-0-shot, png-0-shot and cardinal-0-shot-shuffled-dr, the ASCII, SVG
and PNG ones asking about the walk drawn as a diagram (ASCII art, SVG
source, an image) rather than told, and the last asking a model to draw
the cardinal-direction story as SVG before it answers -- with a
questions.jsonl holding the correct answers and one subdirectory per
model, each with the answers.jsonl that model gave. The questions vary
the number of hops k over 2, 4, 8, ... 2048, ten questions to each k, so
a model's score at k is the count of those ten it got right: 5 if five
were correct. A question the model never answered (a request that
errored) counts as wrong, so that every score is out of ten; how many
are missing is printed, and drawn hatched.

Each experiment is drawn as a heatmap of its own, a row for each model
and a column for each k, every cell shaded by the model's accuracy there
and giving its correct answers over those it has, so 5/7 for five right of
seven answered, with a last column set apart for its accuracy over all the
questions. The DecompSR stories and the experiments asking about a
diagram are drawn again in a combined figure, a panel apiece in a single
column, named for the form the walk is given in: DecompSR, PNG, ASCII and
SVG, beneath a panel for the cardinal-direction stories, Cardinal
Directions. The same results are drawn once more over all k, a row for
each model and a column for each form, to set the forms against each
other, with a column besides for the cardinal-direction stories answered
by first drawing them in SVG (cardinal-0-shot-shuffled-dr), Diagrammatic
Reasoning.

The answers are read by directions.read, which folds the relative terms
(above, upper-left, ...) onto the cardinal ones before comparing.
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pandas as pd

from directions import canonical, read

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
FIGURES = ROOT / "reports" / "figures"
EXPERIMENTS = [
    "cardinal-0-shot-shuffled",
    "decompsr-0-shot-shuffled",
    "png-0-shot",
    "ascii-0-shot",
    "svg-0-shot",
    "cardinal-0-shot-shuffled-dr",
]

# The experiment that tells the walk as a DecompSR story, its heatmap drawn
# untitled and squashed.
TEXT_EXPERIMENT = "decompsr-0-shot-shuffled"

# The models whose names begin with these are left out of every figure, to
# be reported on separately: the agentic runs, agy and Claude Code.
EXCLUDED = ("agy", "claude-code")

# The height in inches of a row of the text experiment's figure and the
# combined one, squashed from the usual 0.5 for them to take less of the page.
SQUASHED_ROW = 0.24

# The height in inches of a row of the overall figure, squashed further, its
# cells holding a single line of score, and the inches it allows besides for
# the form names under it.
OVERALL_ROW = 0.17
OVERALL_MARGIN = 0.75

# What the combined figure calls its panels, by the form the walk is given in.
FORMS = {
    "cardinal-0-shot-shuffled": "Cardinal Directions",
    TEXT_EXPERIMENT: "DecompSR",
    "png-0-shot": "PNG",
    "ascii-0-shot": "ASCII",
    "svg-0-shot": "SVG",
    "cardinal-0-shot-shuffled-dr": "Diagrammatic Reasoning",
}

# The experiments drawn in the overall figure but not the combined one: the
# cardinal stories answered by first drawing them as SVG.
OVERALL_ONLY = {"cardinal-0-shot-shuffled-dr"}

INK = "#0b0b0b"
MUTED = "#52514e"
SURFACE = "#fcfcfb"

# The hues models are given, in this order and never reordered: Okabe and
# Ito's palette, chosen to stay distinct under deuteranopia, protanopia and
# tritanopia alike. Its yellow is left out, being too faint against SURFACE
# to outline a hatched bar. The heatmaps here shade by accuracy instead;
# 03-reb-svg-by.py gives its models these hues.
PALETTE = [
    "#0072b2",  # blue
    "#d55e00",  # vermillion
    "#009e73",  # bluish green
    "#cc79a7",  # reddish purple
    "#56b4e9",  # sky blue
    "#e69f00",  # orange
    "#000000",  # black
]

def read_jsonl(path: Path) -> pd.DataFrame:
    """Return the objects read from a JSONL file, one per non-blank line."""
    with path.open() as lines:
        return pd.DataFrame([json.loads(line) for line in lines if line.strip()])


def scored(questions: Path, answers: Path) -> pd.DataFrame:
    """Return every question with whether the model answered it, and rightly.

    Answers are reduced to one per question -- the first repeat -- and
    joined on id; a question with no answer is kept and scores 0.
    """
    df = read_jsonl(questions)
    given = read_jsonl(answers)
    if "repeat" in given:
        given = given.sort_values("repeat")
    given = given.drop_duplicates(subset="id")[["id", "answer"]]
    df = df.merge(given, on="id", how="left", suffixes=("", "_given"))
    df["expected"] = df["answer"].map(canonical)
    df["given"] = df["answer_given"].map(read)
    df["answered"] = df["answer_given"].notna() & (
        df["answer_given"].astype(str).str.strip() != ""
    )
    df["correct"] = (df["answered"] & (df["given"] == df["expected"])).astype(int)
    return df


def by_hops(df: pd.DataFrame) -> pd.DataFrame:
    """Return, for each k, how many were asked, answered and correct."""
    return df.groupby("length").agg(
        asked=("id", "size"),
        answered=("answered", "sum"),
        correct=("correct", "sum"),
    )


def experiment(name: str) -> dict[str, pd.DataFrame]:
    """Return each model's per-k table for one experiment, by model name.

    A model directory without a non-empty answers.jsonl is still running,
    or never ran, and is passed over, as is a model named in EXCLUDED.
    """
    folder = RAW / name
    questions = folder / "questions.jsonl"
    tables = {}
    for model in sorted(p for p in folder.iterdir() if p.is_dir()):
        if model.name.startswith(EXCLUDED):
            continue
        answers = model / "answers.jsonl"
        if answers.is_file() and answers.stat().st_size:
            tables[model.name] = by_hops(scored(questions, answers))
    return tables


def plot_heatmap(
    results: dict[str, dict[str, pd.DataFrame]],
    path: Path,
    titled: bool = True,
    row_height: float = 0.5,
) -> None:
    """Draw a panel per experiment, a row per model and a cell per k.

    Within a panel the best model is at the top. A cell is shaded by
    accuracy, one hue that darkens to a full score, and carries the
    correct answers over the answers there are. A cell with questions
    unanswered is hatched, which unlike a bar it can be even when the
    model scored 0 there. A column set apart
    at the right, on the same shading, gives the model's accuracy over all
    the questions, the unanswered counted wrong. The panels are sized by
    their models, so that a cell is the same height in each. Untitled, the
    panels go without the experiment's name. A row is row_height inches
    tall, its cells stretched to the width of the figure.
    """
    spans = [len(tables) for tables in results.values()]
    inset = 0.015 / row_height
    figure, panels = plt.subplots(
        len(results),
        1,
        figsize=(11, row_height * (sum(spans) + len(results) - 1) + 1.6),
        sharex=True,
        facecolor=SURFACE,
        squeeze=False,
        height_ratios=spans,
        layout="constrained",
    )
    for axes, (name, tables) in zip(panels.flat, results.items()):
        models = sorted(tables, key=lambda m: tables[m]["correct"].sum())
        # A k with no answers at all is left blank, NaN going unshaded.
        accuracy = pd.DataFrame(
            {
                m: (tables[m]["correct"] / tables[m]["asked"]).where(
                    tables[m]["answered"] > 0
                )
                for m in models
            }
        ).T
        overall = pd.Series(
            {m: tables[m]["correct"].sum() / tables[m]["asked"].sum() for m in models}
        )
        hops = list(accuracy.columns)
        summary = len(hops) + 0.3

        axes.set_facecolor(SURFACE)
        if titled:
            axes.set_title(name, color=INK, loc="left", fontsize=11, pad=6)
        mesh = axes.pcolormesh(
            accuracy.to_numpy(),
            cmap="Blues",
            vmin=0,
            vmax=1,
            edgecolors=SURFACE,
            linewidth=2,
        )
        axes.pcolormesh(
            [summary, summary + 1],
            range(len(models) + 1),
            overall.to_frame().to_numpy(),
            cmap="Blues",
            vmin=0,
            vmax=1,
            edgecolors=SURFACE,
            linewidth=2,
        )
        for row, model in enumerate(models):
            table = tables[model]
            axes.text(
                summary + 0.5,
                row + 0.5,
                f"{overall[model]:.2f}",
                ha="center",
                va="center",
                fontsize=8,
                fontweight="bold",
                color=SURFACE if overall[model] > 0.7 else INK,
            )
            for column, k in enumerate(hops):
                value = accuracy.loc[model, k]
                if pd.isna(value):
                    continue
                dark = value > 0.7
                complete = table.loc[k, "answered"] == table.loc[k, "asked"]
                if not complete:
                    axes.add_patch(
                        # Inset, to keep the gap between cells.
                        Rectangle(
                            (column + 0.025, row + inset),
                            0.95,
                            1 - 2 * inset,
                            fill=False,
                            hatch="////",
                            edgecolor=SURFACE if dark else MUTED,
                            linewidth=0,
                        )
                    )
                axes.text(
                    column + 0.5,
                    row + 0.5,
                    f"{table.loc[k, 'correct']}/{table.loc[k, 'answered']}",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color=INK if not complete or not dark else SURFACE,
                    # A hatched cell is backed, for its score to read on it.
                    bbox=None
                    if complete
                    else dict(facecolor=SURFACE, edgecolor="none", pad=1),
                )

        axes.set_xticks([*(i + 0.5 for i in range(len(hops))), summary + 0.5])
        axes.set_xticklabels([*hops, "All k"])
        axes.set_yticks([i + 0.5 for i in range(len(models))])
        axes.tick_params(colors=MUTED, length=0)
        axes.set_yticklabels(models, color=INK)
        for side in axes.spines.values():
            side.set_visible(False)

    # Centred under the k alone, the summary column being none of them.
    panels.flat[-1].set_xlabel(
        "Hops k", color=MUTED, x=len(hops) / 2 / (summary + 1)
    )

    # Its aspect grows with the rows, for it to span the panels at one width.
    bar = figure.colorbar(
        mesh,
        ax=panels,
        fraction=0.025,
        pad=0.02,
        aspect=5.4 * row_height * sum(spans),
    )
    bar.set_label("Accuracy", color=MUTED)
    bar.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1])
    bar.ax.tick_params(colors=MUTED, length=0)
    bar.outline.set_visible(False)

    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)


def overall_accuracy(results: dict[str, dict[str, pd.DataFrame]]) -> pd.DataFrame:
    """Return each model's accuracy over all k, a column per form.

    The rows are ranked by accuracy summed across them, a form a model was
    not run on adding nothing, from the worst to the best, the order in
    which plot_overall draws them from the bottom up. Other scripts rank
    their models by it too, best first, to match the overall heatmap.
    """
    accuracy = pd.DataFrame(
        {
            # A form with no answers at all is left blank, as one not run.
            form: {
                m: t["correct"].sum() / t["asked"].sum()
                if t["answered"].sum() > 0
                else float("nan")
                for m, t in tables.items()
            }
            for form, tables in results.items()
        }
    )
    return accuracy.loc[accuracy.sum(axis=1).sort_values().index]


def plot_overall(results: dict[str, dict[str, pd.DataFrame]], path: Path) -> None:
    """Draw a row per model and a cell per form, of its score over all k.

    A cell is shaded by accuracy, the unanswered counted wrong, and carries
    the correct answers over the answers there are, hatched if any are
    missing, as in plot_heatmap. A model not run on a form has an empty
    cell there. The model with the highest accuracy summed across its row
    is at the top, a form it was not run on adding nothing, and the form
    with the highest accuracy summed down its column is at the left, a
    model not run on it adding nothing and DeepSeek, not run on PNG, left
    out of that sum.
    """
    accuracy = overall_accuracy(results)
    # DeepSeek was not run on PNG, so it is left out of the column order
    # lest it drag the PNG column down.
    ranked = accuracy[~accuracy.index.str.contains("deepseek", case=False)]
    accuracy = accuracy[ranked.sum().sort_values(ascending=False).index]
    models = list(accuracy.index)
    forms = list(accuracy.columns)

    figure, axes = plt.subplots(
        figsize=(8.2, OVERALL_ROW * len(models) + OVERALL_MARGIN),
        facecolor=SURFACE,
        layout="constrained",
    )
    axes.set_facecolor(SURFACE)
    mesh = axes.pcolormesh(
        accuracy.to_numpy(),
        cmap="Blues",
        vmin=0,
        vmax=1,
        edgecolors=SURFACE,
        linewidth=2,
    )
    inset = 0.015 / OVERALL_ROW
    for row, model in enumerate(models):
        for column, form in enumerate(forms):
            value = accuracy.loc[model, form]
            if pd.isna(value):
                continue
            table = results[form][model]
            dark = value > 0.7
            complete = (table["answered"] == table["asked"]).all()
            if not complete:
                axes.add_patch(
                    # Inset, to keep the gap between cells.
                    Rectangle(
                        (column + 0.025, row + inset),
                        0.95,
                        1 - 2 * inset,
                        fill=False,
                        hatch="////",
                        edgecolor=SURFACE if dark else MUTED,
                        linewidth=0,
                    )
                )
            axes.text(
                column + 0.5,
                row + 0.5,
                f"{table['correct'].sum()}/{table['answered'].sum()}",
                ha="center",
                va="center",
                fontsize=8,
                color=INK if not complete or not dark else SURFACE,
                # A hatched cell is backed, for its score to read on it.
                bbox=None
                if complete
                else dict(facecolor=SURFACE, edgecolor="none", pad=1),
            )

    axes.set_xticks([i + 0.5 for i in range(len(forms))])
    # A word to a line, for a long name not to run into the next.
    axes.set_xticklabels([form.replace(" ", "\n") for form in forms])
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
        aspect=5.4 * OVERALL_ROW * len(models),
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
        description="Compare models' scores by hop count across experiments.",
    )
    parser.add_argument(
        "experiments",
        nargs="*",
        default=EXPERIMENTS,
        help=f"prompt sets under data/raw (default: {' '.join(EXPERIMENTS)})",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=FIGURES / "score-heatmap-comparison.pdf",
        help="where to write the combined figure; each experiment's own "
        "is written beside it as score-heatmap-<experiment>.pdf",
    )
    args = parser.parse_args(argv[1:])

    results = {}
    for name in args.experiments:
        if not (RAW / name / "questions.jsonl").is_file():
            print(f"No questions.jsonl under {RAW / name}", file=sys.stderr)
            return 1
        results[name] = experiment(name)

    for name, tables in results.items():
        print(f"== {name}")
        if not tables:
            print("(no finished runs)\n")
            continue
        correct = pd.DataFrame({m: t["correct"] for m, t in tables.items()})
        correct.index.name = "k"
        print(correct.to_string())
        missing = {
            m: int((t["asked"] - t["answered"]).sum()) for m, t in tables.items()
        }
        totals = {m: int(t["correct"].sum()) for m, t in tables.items()}
        asked = {m: int(t["asked"].sum()) for m, t in tables.items()}
        for m in tables:
            note = f", {missing[m]} unanswered" if missing[m] else ""
            print(f"  {m}: {totals[m]} / {asked[m]}{note}")
        print()

    for name, tables in results.items():
        if tables:
            path = args.output.with_name(f"score-heatmap-{name}{args.output.suffix}")
            alone = name == TEXT_EXPERIMENT
            plot_heatmap(
                {name: tables},
                path,
                titled=not alone,
                row_height=SQUASHED_ROW if alone else 0.5,
            )
            print(f"Plot: {path}")
    overall = {FORMS.get(n, n): t for n, t in results.items() if t}
    combined = {
        FORMS.get(n, n): t
        for n, t in results.items()
        if t and n not in OVERALL_ONLY
    }
    if combined:
        plot_heatmap(combined, args.output, row_height=SQUASHED_ROW)
        print(f"Plot: {args.output}")
    if overall:
        path = args.output.with_name(f"score-heatmap-overall{args.output.suffix}")
        plot_overall(overall, path)
        print(f"Plot: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
