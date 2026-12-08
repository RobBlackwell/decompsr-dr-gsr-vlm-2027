#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib", "numpy", "pillow"]
# ///
"""Draw one walk as each representation shows it, side by side, for the paper.

The three panels are the story as the DecompSR prompt gives it (its
sentences shuffled), the PNG diagram, and the ASCII diagram, all of the same
walk. Experiments number their questions alike, so a question id picks out
the same walk in each; that the three agree is checked before drawing.

The PNG is cropped to its drawing, since the walk fills little of its canvas.
There are no titles: the figure is captioned in the paper.

Written to reports/figures/fig-example.pdf.
"""

import argparse
import json
import re
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "reports" / "figures"

INK = "#0b0b0b"
FONT_SIZE = 8
WRAP = 36
LABEL = re.compile(r"\b[A-Z]{3}\b")


def read_question(experiment: str, question: int) -> dict:
    with open(RAW / experiment / "questions.jsonl") as lines:
        return next(row for row in map(json.loads, lines) if row["id"] == question)


def read_story(question: int) -> tuple[list[str], str]:
    """The story's sentences as the prompt orders them, and the prompt's query."""
    prompt = read_question("decompsr-0-shot-shuffled", question)["question"]
    story, query = prompt.split("\n\n")[-2:]
    return story.splitlines(), query


def crop(image: np.ndarray, margin: int = 6) -> np.ndarray:
    """The image cut down to what is drawn on it, less a small margin."""
    rows, columns = np.nonzero((image[..., :3] < 250).any(axis=2))
    top, bottom = max(rows.min() - margin, 0), rows.max() + margin + 1
    left, right = max(columns.min() - margin, 0), columns.max() + margin + 1
    return image[top:bottom, left:right]


def check(question: int, story: list[str], query: str, ascii_art: str) -> None:
    """Fail unless the story, diagrams and questions are all of one walk."""
    png, text = (read_question(e, question) for e in ("png-0-shot", "ascii-0-shot"))
    decompsr = read_question("decompsr-0-shot-shuffled", question)
    if not png["question"] == text["question"] == query:
        raise ValueError(f"question {question}: the queries differ")
    if not png["answer"] == text["answer"] == decompsr["answer"]:
        raise ValueError(f"question {question}: the answers differ")
    labels = set(LABEL.findall(" ".join(story)))
    if labels != set(LABEL.findall(ascii_art)):
        raise ValueError(f"question {question}: the labels differ")


def draw(question: int, path: Path) -> None:
    story, query = read_story(question)
    ascii_art = (RAW / "ascii-0-shot" / f"{question}.txt").read_text().rstrip("\n")
    check(question, story, query, ascii_art)
    image = crop(np.asarray(Image.open(RAW / "png-0-shot" / f"{question}.png")))

    plt.rcParams["pdf.fonttype"] = 42
    figure, panels = plt.subplots(
        1, 3, figsize=(6.5, 2.0), gridspec_kw={"width_ratios": [1.3, 1, 0.8]})
    for axes in panels:
        axes.set_axis_off()

    wrapped = "\n".join(
        textwrap.fill(line, WRAP, subsequent_indent="  ") for line in story)
    panels[0].text(0, 0.5, wrapped, transform=panels[0].transAxes, va="center",
                   ha="left", color=INK, fontsize=FONT_SIZE, linespacing=1.3)
    panels[1].imshow(image, interpolation="none")
    panels[2].text(0.5, 0.5, ascii_art, transform=panels[2].transAxes, va="center",
                   ha="center", multialignment="left", color=INK,
                   fontsize=FONT_SIZE, family="DejaVu Sans Mono", linespacing=1.1)

    figure.tight_layout(pad=0.2, w_pad=1)
    figure.savefig(path, bbox_inches="tight", facecolor="white", dpi=300)
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--question", type=int, default=15,
                        help="question id of the walk (k = 4 is 11 to 20)")
    parser.add_argument("--out", type=Path, default=OUT / "fig-example.pdf")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    draw(args.question, args.out)


if __name__ == "__main__":
    main()
