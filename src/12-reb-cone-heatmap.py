#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib"]
# ///
"""Score the models again, also allowing the cone reading of a direction.

The gold answers are strict: a point is north of another only if it is
straight above it, and anything off the axes is one of the diagonals, so
that a walk ending at dx = -1, dy = +5 is north-west. Some models read a
direction instead as a 45 degree cone about it, so that the same walk ends
north, being only 11 degrees from straight up. The SVG and DecompSR prompts
never say which is meant. Here an answer is counted right if it is right on
either reading: the strict gold answer, or the one of the eight directions
whose cone holds the displacement from the start of the walk to its end. No
displacement of whole squares lies on the boundary of two cones, since
tan 22.5 degrees is irrational, so the cone answer is never in doubt. Where
the displacement is along an axis or a diagonal the two readings agree.

The displacement is taken from data/raw/labelled-walks/walks.jsonl, whose
n-th walk is the one question n asks about in every experiment; the strict
answer computed from it is checked against the experiment's gold answer.

The scores are drawn as 01-reb-analyse.py draws score-heatmap-overall.pdf,
a row per model and a cell per form over all k, the models and forms ranked
by the liberal scores. Written to reports/figures/score-heatmap-overall-cone.pdf;
the existing figures are left alone. A table of the strict and liberal
correct answers for each model and form is printed besides.
"""

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

import pandas as pd

from directions import COMPASS


def load(name: str, filename: str):
    """Load one of the numbered scripts, whose names Python cannot import."""
    spec = importlib.util.spec_from_file_location(
        name, Path(__file__).resolve().parent / filename
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The reading of answers, the experiments and the figure come from
# 01-reb-analyse.py.
analyse = load("analyse", "01-reb-analyse.py")

WALKS = analyse.RAW / "labelled-walks" / "walks.jsonl"
OUT = analyse.FIGURES / "score-heatmap-overall-cone.pdf"


def sign(v: int) -> int:
    """Return -1, 0 or 1 as v is negative, zero or positive."""
    return (v > 0) - (v < 0)


def strict(dx: int, dy: int) -> str:
    """Return the gold direction of a displacement: off an axis, a diagonal."""
    # COMPASS runs anticlockwise from east in steps of 45 degrees.
    return COMPASS[round(math.degrees(math.atan2(sign(dy), sign(dx))) / 45) % 8]


def cone(dx: int, dy: int) -> str:
    """Return the direction whose 45 degree cone holds a displacement."""
    return COMPASS[round(math.degrees(math.atan2(dy, dx)) / 45) % 8]


def displacements() -> dict[int, tuple[int, int]]:
    """Return each question id's displacement from the walk's start to its end."""
    moves = {}
    with WALKS.open() as lines:
        walks = [json.loads(line) for line in lines if line.strip()]
    for n, walk in enumerate(walks, start=1):
        start, end = walk["start"], walk["end"]
        moves[n] = (end["x"] - start["x"], end["y"] - start["y"])
    return moves


def scored(questions: Path, answers: Path, moves: dict) -> pd.DataFrame:
    """Return every question scored strictly, as correct, and liberally.

    The strict score is 01-reb-analyse.py's own; the liberal one, in
    correct_cone, also counts an answer giving the cone direction.
    """
    df = analyse.scored(questions, answers)
    gold = df["id"].map(lambda n: strict(*moves[n]))
    if not (gold == df["expected"]).all():
        raise ValueError(f"{questions}: gold answers do not match the walks")
    df["cone"] = df["id"].map(lambda n: cone(*moves[n]))
    df["correct_cone"] = (
        df["answered"] & ((df["given"] == df["expected"]) | (df["given"] == df["cone"]))
    ).astype(int)
    return df


def experiment(name: str, moves: dict) -> dict[str, pd.DataFrame]:
    """Return each model's per-k table for one experiment, scored liberally.

    The tables are as 01-reb-analyse.py's by_hops gives them, its correct
    column the liberal score, with the strict one kept as correct_strict.
    Models are passed over as by 01-reb-analyse.py's experiment.
    """
    folder = analyse.RAW / name
    questions = folder / "questions.jsonl"
    tables = {}
    for model in sorted(p for p in folder.iterdir() if p.is_dir()):
        if model.name.startswith(analyse.EXCLUDED):
            continue
        answers = model / "answers.jsonl"
        if answers.is_file() and answers.stat().st_size:
            df = scored(questions, answers, moves)
            tables[model.name] = df.groupby("length").agg(
                asked=("id", "size"),
                answered=("answered", "sum"),
                correct=("correct_cone", "sum"),
                correct_strict=("correct", "sum"),
            )
    return tables


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0],
        description="Draw the overall heatmap, allowing the cone reading too.",
    )
    parser.add_argument(
        "experiments",
        nargs="*",
        default=analyse.EXPERIMENTS,
        help=f"prompt sets under data/raw (default: {' '.join(analyse.EXPERIMENTS)})",
    )
    parser.add_argument(
        "-o", "--output", type=Path, default=OUT, help=f"the figure (default: {OUT})"
    )
    args = parser.parse_args(argv[1:])

    moves = displacements()
    results = {}
    for name in args.experiments:
        if not (analyse.RAW / name / "questions.jsonl").is_file():
            print(f"No questions.jsonl under {analyse.RAW / name}", file=sys.stderr)
            return 1
        tables = experiment(name, moves)
        if tables:
            results[analyse.FORMS.get(name, name)] = tables

    # Each cell as strict -> liberal correct answers, out of 110.
    print("Correct answers, strict -> strict or cone")
    table = pd.DataFrame(
        {
            form: {
                m: f"{int(t['correct_strict'].sum())} -> {int(t['correct'].sum())}"
                for m, t in tables.items()
            }
            for form, tables in results.items()
        }
    ).fillna("")
    print(table.to_string())

    analyse.plot_overall(results, args.output)
    print(f"Plot: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
