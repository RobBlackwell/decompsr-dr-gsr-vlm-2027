#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib"]
# ///
"""Count how often each direction is the correct answer to the 110 questions.

The questions are those of decompsr-0-shot-shuffled, ten walks to each hop
count k over 2, 4, 8, ... 2048. Every experiment asks about the same walks
with the same question ids, so the correct answers ought to be the same in
each; that they are, once folded onto the cardinal terms by
directions.canonical, is checked for every experiment under data/raw before
counting, since the counts stand for all of them.

The counts are printed as a table, a row for each direction and a column for
each k with a last column for their total, and the totals are drawn as a bar
chart, a bar for each of the eight directions in compass order, clockwise
from north, each bar labelled with its count. A model that always gave the
commonest direction would score that count out of 110, a baseline that is
printed beneath the table.

Written to reports/figures/answer-directions.pdf.
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from directions import RELATIVE, canonical

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
FIGURES = ROOT / "reports" / "figures"

# The experiment whose questions are counted; the others are checked against it.
REFERENCE = "decompsr-0-shot-shuffled"

# The eight directions clockwise from north, as cardinal terms, and the
# relative terms DecompSR asks for them by, which the chart labels them with.
ORDER = ["north", "north-east", "east", "south-east",
         "south", "south-west", "west", "north-west"]
RELATIVE_TERM = {cardinal: relative for relative, cardinal in RELATIVE.items()}

INK = "#0b0b0b"
MUTED = "#52514e"
SURFACE = "#fcfcfb"
BAR = "#0072b2"  # the first hue of the palette in 01-reb-analyse.py


def read_answers(experiment: str) -> pd.DataFrame:
    """Return each question's id, hop count and correct answer as a cardinal term."""
    with open(RAW / experiment / "questions.jsonl") as lines:
        rows = [json.loads(line) for line in lines if line.strip()]
    table = pd.DataFrame(rows)[["id", "length", "answer"]]
    table["answer"] = table["answer"].map(canonical)
    return table.set_index("id")


def check(reference: pd.DataFrame) -> list[str]:
    """Return the experiments whose correct answers differ from the reference's."""
    differing = []
    for path in sorted(RAW.glob("*/questions.jsonl")):
        other = read_answers(path.parent.name)
        shared = reference.index.intersection(other.index)
        if not (reference.loc[shared, "answer"] == other.loc[shared, "answer"]).all():
            differing.append(path.parent.name)
    return differing


def counts(answers: pd.DataFrame) -> pd.DataFrame:
    """Return the number of questions with each direction as answer, by k."""
    table = pd.crosstab(answers["answer"], answers["length"])
    table = table.reindex(ORDER, fill_value=0)
    table.index.name = "direction"
    table.columns.name = "k"
    table["total"] = table.sum(axis=1)
    return table


def draw(totals: pd.Series, path: Path) -> None:
    plt.rcParams["pdf.fonttype"] = 42
    figure, axes = plt.subplots(figsize=(3.3, 1.9))
    figure.set_facecolor(SURFACE)
    axes.set_facecolor(SURFACE)

    positions = range(len(totals))
    bars = axes.bar(positions, totals.values, width=0.7, color=BAR,
                    edgecolor=SURFACE, linewidth=1)
    axes.bar_label(bars, color=INK, fontsize=7, padding=2)

    axes.set_xticks(list(positions),
                    [RELATIVE_TERM[d] for d in totals.index],
                    rotation=45, ha="right", rotation_mode="anchor")
    axes.set_ylabel("questions", color=MUTED, fontsize=8)
    axes.set_ylim(0, totals.max() * 1.15)
    axes.tick_params(colors=MUTED, labelsize=7, length=0)
    axes.grid(axis="y", color=MUTED, alpha=0.2, linewidth=0.5)
    axes.set_axisbelow(True)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(MUTED)

    figure.tight_layout(pad=0.3)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, facecolor=SURFACE)
    plt.close(figure)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0],
        description="Count the correct answers to the questions by direction.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=FIGURES / "answer-directions.pdf",
        help="where to write the bar chart",
    )
    args = parser.parse_args(argv[1:])

    answers = read_answers(REFERENCE)
    if answers["answer"].isna().any():
        print(f"{REFERENCE}: an answer names no direction", file=sys.stderr)
        return 1
    differing = check(answers)
    if differing:
        print(f"Correct answers differ from {REFERENCE} in: "
              f"{', '.join(differing)}", file=sys.stderr)
        return 1

    table = counts(answers)
    print(table.to_string())
    total = int(table["total"].sum())
    commonest = table["total"].idxmax()
    print(f"\n{total} questions; always answering {RELATIVE_TERM[commonest]} "
          f"would score {table.loc[commonest, 'total']}/{total}.")

    draw(table["total"], args.output)
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
