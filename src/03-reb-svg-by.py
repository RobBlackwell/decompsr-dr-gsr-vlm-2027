#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib"]
# ///
"""Compare the models' accuracy by hop count when the walk is cut into pieces.

Each experiment is a prompt set under data/raw -- by default svg-by1,
svg-by2, svg-by4 and svg-by8 -- asking about a walk drawn not as one SVG
but as a run of them, each showing m steps of the walk (1, 2, 4 or 8) with
the walk's own labels, so that a model must chain k/m diagrams to answer.
Each has a questions.jsonl holding the correct answers and one
subdirectory per model, each with the answers.jsonl that model gave. A
model's accuracy at k is the share of the questions at that k it got
right; a question it never answered counts as wrong, and how many are
missing is printed.

Each model is drawn in a panel of its own, with a bar per experiment side
by side at each k, so that the cost of cutting a walk into finer pieces
can be read at each k. The answers are read by directions.read.
"""

import argparse
import importlib.util
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import pandas as pd

from directions import canonical, read

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
FIGURES = ROOT / "reports" / "figures"
EXPERIMENTS = ["svg-by1", "svg-by2", "svg-by4", "svg-by8"]

# The tables and colours are shared with 01-reb-analyse.py, whose name is not
# one Python can import by.
_spec = importlib.util.spec_from_file_location(
    "analyse", Path(__file__).resolve().parent / "01-reb-analyse.py"
)
analyse = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(analyse)

INK = analyse.INK
MUTED = analyse.MUTED
SURFACE = analyse.SURFACE
PALETTE = analyse.PALETTE

def scored(questions: Path, answers: Path) -> pd.DataFrame:
    """Return every question with whether the model answered it, and rightly.

    As analyse.scored, but with the ids made integers on both sides, the
    answers giving them as strings.
    """
    df = analyse.read_jsonl(questions)
    given = analyse.read_jsonl(answers)
    if "repeat" in given:
        given = given.sort_values("repeat")
    given = given.drop_duplicates(subset="id")[["id", "answer"]]
    df["id"] = df["id"].astype(int)
    given["id"] = given["id"].astype(int)
    df = df.merge(given, on="id", how="left", suffixes=("", "_given"))
    df["expected"] = df["answer"].map(canonical)
    df["given"] = df["answer_given"].map(read)
    df["answered"] = df["answer_given"].notna() & (
        df["answer_given"].astype(str).str.strip() != ""
    )
    df["correct"] = (df["answered"] & (df["given"] == df["expected"])).astype(int)
    return df


def experiment(name: str) -> dict[str, pd.DataFrame]:
    """Return each model's per-k table for one experiment, by model name.

    A model directory without a non-empty answers.jsonl is still running,
    or never ran, and is passed over.
    """
    folder = RAW / name
    questions = folder / "questions.jsonl"
    tables = {}
    for model in sorted(p for p in folder.iterdir() if p.is_dir()):
        answers = model / "answers.jsonl"
        if answers.is_file() and answers.stat().st_size:
            table = analyse.by_hops(scored(questions, answers))
            table["accuracy"] = table["correct"] / table["asked"]
            tables[model.name] = table
    return tables


def plot(results: dict[str, dict[str, pd.DataFrame]], path: Path) -> None:
    """Draw accuracy by k, a panel per model and a bar per experiment at each k."""
    models = sorted({m for tables in results.values() for m in tables})
    hue = {name: PALETTE[i % len(PALETTE)] for i, name in enumerate(results)}
    hops = sorted(
        {k for tables in results.values() for t in tables.values() for k in t.index}
    )
    # The k are spaced evenly, a group of bars apiece, rather than on a log
    # axis, so that every group is the same width. Each experiment keeps its
    # place in the group even at a k it does not reach.
    place = {k: i for i, k in enumerate(hops)}
    width = 0.8 / max(1, len(results))

    figure, panels = plt.subplots(
        1,
        len(models),
        figsize=(1.5 + 4.5 * len(models), 4),
        sharey=True,
        squeeze=False,
        facecolor=SURFACE,
    )
    for axes, model in zip(panels[0], models):
        axes.set_facecolor(SURFACE)
        for side in ("top", "right"):
            axes.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axes.spines[side].set_color(MUTED)
            axes.spines[side].set_alpha(0.4)
        axes.tick_params(colors=MUTED)
        axes.grid(axis="y", color=MUTED, alpha=0.15, linewidth=1)
        axes.set_axisbelow(True)
        axes.set_title(model, color=INK, loc="left", fontsize=11)
        for n, (name, tables) in enumerate(results.items()):
            if model not in tables:
                continue
            table = tables[model]
            offset = (n - (len(results) - 1) / 2) * width
            complete = table["answered"] == table["asked"]
            # A solid bar where every question was answered; hatched where
            # some were missing, so a low score from errors reads as such.
            for full, style in (
                (True, dict(color=hue[name], edgecolor=SURFACE, linewidth=0.5)),
                (False, dict(facecolor=SURFACE, edgecolor=hue[name], hatch="////")),
            ):
                part = table[complete == full]
                axes.bar(
                    [place[k] + offset for k in part.index],
                    part["accuracy"],
                    width=width,
                    **style,
                )
                # An accuracy of 0 draws no bar, so it is marked with a dot
                # at the foot of where the bar would be, hollow if some were
                # unanswered, so it reads apart from an experiment that is
                # absent.
                zero = part[part["accuracy"] == 0]
                axes.plot(
                    [place[k] + offset for k in zero.index],
                    [0.025] * len(zero),
                    linestyle="none",
                    marker="o",
                    markersize=min(6, 60 * width),
                    markerfacecolor=hue[name] if full else SURFACE,
                    markeredgecolor=hue[name],
                    markeredgewidth=1.5,
                )
        axes.set_xticks(range(len(hops)))
        axes.set_xticklabels(hops)
        axes.set_xlim(-0.6, len(hops) - 0.4)
        axes.set_xlabel("Hops k", color=MUTED)
        axes.set_ylim(0, 1.04)
    panels[0][0].set_ylabel("Accuracy", color=MUTED)

    handles = [Patch(facecolor=hue[n], edgecolor=SURFACE) for n in results]
    handles.append(Patch(facecolor=SURFACE, edgecolor=MUTED, hatch="////"))
    handles.append(
        Line2D(
            [],
            [],
            color=MUTED,
            linestyle="none",
            marker="o",
            markersize=6,
            markeredgewidth=1.5,
        )
    )
    legend = panels[0][-1].legend(
        handles,
        [*results, "some unanswered", "scored 0"],
        loc="upper left",
        bbox_to_anchor=(1.02, 1.0),
        frameon=False,
        fontsize=9,
        labelcolor=MUTED,
        title="Diagrams",
        title_fontsize=9,
    )
    legend.get_title().set_color(MUTED)
    legend._legend_box.align = "left"

    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0],
        description="Compare models' accuracy by hop count across svg-by<m>.",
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
        default=FIGURES / "accuracy-by-hops-svg-by.pdf",
        help="where to write the figure",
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
        accuracy = pd.DataFrame({m: t["accuracy"] for m, t in tables.items()})
        accuracy.index.name = "k"
        print(accuracy.round(2).to_string())
        for m, t in tables.items():
            missing = int((t["asked"] - t["answered"]).sum())
            note = f", {missing} unanswered" if missing else ""
            print(f"  {m}: {int(t['correct'].sum())} / {int(t['asked'].sum())}{note}")
        print()

    if not any(results.values()):
        print("No finished runs to plot", file=sys.stderr)
        return 1
    plot(results, args.output)
    print(f"Plot: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
