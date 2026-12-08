#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas", "matplotlib", "numpy"]
# ///
"""Compare the tokens models spend on answers they get right and wrong.

The experiments are those of the combined heatmap of 01-reb-analyse.py,
the walk told as a DecompSR story or in cardinal directions, or drawn as a
PNG image, SVG source or ASCII art, scored as there, one answer to a
question, the first repeat, by directions.read. The tokens an answer took
are those the model wrote, its reasoning included: an OpenAI-style
response's completion_tokens, which count the reasoning tokens with the
rest, or a Gemini one's candidatesTokenCount and thoughtsTokenCount
together. The prompt's tokens are left out, since they are the same for
every model told the same walk and grow with k whatever the model does. A
question never answered, a request that errored, has no tokens to count
and is left out, as is a model named in 01-reb-analyse.py's EXCLUDED.

Each experiment is drawn as a figure of its own, the answers of all its
models pooled, with a split violin for each of the eight directions a
correct answer can be, in compass order clockwise from north: the left
half, in blue, the distribution of the tokens of the answers that were
right, the right half, in vermillion, those that were wrong, each with a
line at its median and the number of answers beneath it. The tokens are
on a logarithmic scale, since a model may answer in ten or think for ten
thousand. A last figure pools the answers of all five experiments.

The models differ in their spending by orders of magnitude, and in how
often they are wrong, so a pooled violin mixes them: fm, which answers in a
few tokens and is often wrong, fills the lower half of the wrong answers'
violins, and can make wrong answers look cheaper than right ones when within
every other model they are dearer. Each figure is therefore drawn a second
time with each answer's tokens over the median of all the answers its model
gave in that experiment, so that 1 is what the model usually spends and
every model is set against itself alone. The median tokens of each model's
right and wrong answers are printed for each experiment besides.

The same medians are tabulated for the paper, for each experiment and for
all five pooled, a row for each model and, for each direction, a column for its
right answers beside one for its wrong, written as LaTeX with booktabs. A
median of fewer than MANY answers is greyed, so that a reader does not take
one or two answers for a trend, and a direction a model never answered so
is left with a dash.

Written to reports/figures/token-violins-<form>.pdf, a figure for each of
decompsr, cardinal, png, svg and ascii, and token-violins-combined.pdf,
each with a token-violins-<form>-relative.pdf beside it, and the table to
reports/figures/token-medians.tex, with a token-medians-<form>.tex for each
experiment alone, ready to be read into a LaTeX document by \\input.
"""

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from directions import RELATIVE

# The scoring and the colours are shared with 01-reb-analyse.py, whose name
# is not one Python can import by.
_spec = importlib.util.spec_from_file_location(
    "analyse", Path(__file__).resolve().parent / "01-reb-analyse.py"
)
analyse = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(analyse)

RAW = analyse.RAW
FIGURES = analyse.FIGURES
INK = analyse.INK
MUTED = analyse.MUTED
SURFACE = analyse.SURFACE

# The experiments drawn, each with the name its figure's file is given.
EXPERIMENTS = {
    "decompsr-0-shot-shuffled": "decompsr",
    "cardinal-0-shot-shuffled": "cardinal",
    "png-0-shot": "png",
    "svg-0-shot": "svg",
    "ascii-0-shot": "ascii",
}

# The eight directions clockwise from north, as cardinal terms, and the
# relative terms DecompSR asks for them by, which the figures label them
# with, as answer-directions.pdf does.
ORDER = ["north", "north-east", "east", "south-east",
         "south", "south-west", "west", "north-west"]
RELATIVE_TERM = {cardinal: relative for relative, cardinal in RELATIVE.items()}

# The first two hues of the palette, for the right answers and the wrong.
RIGHT = analyse.PALETTE[0]
WRONG = analyse.PALETTE[1]

# The fewest answers whose median the table prints in full; one of fewer is
# greyed.
MANY = 5


def output_tokens(response) -> int | None:
    """Return the tokens a response says the model wrote, or None if unsaid."""
    if not isinstance(response, dict):
        return None
    if "usageMetadata" in response:
        usage = response["usageMetadata"]
        if "candidatesTokenCount" not in usage and "thoughtsTokenCount" not in usage:
            return None
        return usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
    usage = response.get("usage")
    if isinstance(usage, dict) and "completion_tokens" in usage:
        return usage["completion_tokens"]
    return None


def tokens(answers: Path) -> pd.DataFrame:
    """Return the tokens of each question's answer, the first repeat, by id."""
    rows = []
    with answers.open() as lines:
        for line in lines:
            if line.strip():
                given = json.loads(line)
                rows.append({
                    "id": given["id"],
                    "repeat": given.get("repeat", 0),
                    "tokens": output_tokens(given.get("response")),
                })
    table = pd.DataFrame(rows).sort_values("repeat")
    return table.drop_duplicates(subset="id")[["id", "tokens"]]


def experiment(name: str) -> pd.DataFrame:
    """Return every answered question of an experiment, from every model.

    Each row has the model, the correct answer as a cardinal term, whether
    the model's was right, the tokens it took to give and those tokens over
    the median of all the model's answers there, its relative tokens.
    """
    folder = RAW / name
    questions = folder / "questions.jsonl"
    frames = []
    for model in sorted(p for p in folder.iterdir() if p.is_dir()):
        if model.name.startswith(analyse.EXCLUDED):
            continue
        answers = model / "answers.jsonl"
        if not (answers.is_file() and answers.stat().st_size):
            continue
        df = analyse.scored(questions, answers).merge(tokens(answers), on="id")
        df = df[df["answered"] & df["tokens"].notna()]
        df = df.assign(model=model.name, experiment=name,
                       relative=df["tokens"] / df["tokens"].median())
        frames.append(df[["experiment", "model", "length", "expected",
                          "correct", "tokens", "relative"]])
    return pd.concat(frames, ignore_index=True)


def half(axes, values: np.ndarray, position: float, side: str, colour: str) -> None:
    """Draw half a violin of log10 tokens at position, to the side given.

    Fewer than two distinct values have no spread to draw, and are marked
    by a short line at their value instead.
    """
    if len(np.unique(values)) < 2:
        offset = -0.3 if side == "low" else 0.0
        for value in np.unique(values):
            axes.hlines(value, position + offset, position + offset + 0.3,
                        color=colour, linewidth=1)
        return
    parts = axes.violinplot([values], positions=[position], widths=0.85,
                            side=side, showextrema=False, showmedians=True)
    for body in parts["bodies"]:
        body.set_facecolor(colour)
        body.set_edgecolor(colour)
        body.set_alpha(0.55)
        body.set_linewidth(0.6)
    parts["cmedians"].set_color(INK)
    parts["cmedians"].set_linewidth(0.8)


def draw(df: pd.DataFrame, path: Path, title: str | None = None,
         relative: bool = False) -> None:
    """Draw a split violin of the tokens of right and wrong answers by direction.

    Relative, the tokens drawn are each answer's over its model's median.
    """
    plt.rcParams["pdf.fonttype"] = 42
    figure, axes = plt.subplots(figsize=(3.3, 2.3))
    figure.set_facecolor(SURFACE)
    axes.set_facecolor(SURFACE)

    if relative:
        logged = np.log10(df["relative"].clip(lower=1e-3).astype(float))
    else:
        logged = np.log10(df["tokens"].clip(lower=1).astype(float))
    floor = np.floor(logged.min())
    for position, direction in enumerate(ORDER):
        here = df["expected"] == direction
        for correct, side, colour in ((1, "low", RIGHT), (0, "high", WRONG)):
            values = logged[here & (df["correct"] == correct)].to_numpy()
            if len(values):
                half(axes, values, position, side, colour)
            axes.text(position + (-0.03 if correct else 0.03), floor - 0.15,
                      str(len(values)), color=colour, fontsize=4.5,
                      ha="right" if correct else "left", va="top")

    axes.set_xticks(range(len(ORDER)), [RELATIVE_TERM[d] for d in ORDER],
                    rotation=45, ha="right", rotation_mode="anchor")
    top = np.ceil(logged.max())
    ticks = np.arange(floor, top + 1)
    axes.set_yticks(ticks, [f"$10^{{{int(t)}}}$" for t in ticks])
    axes.set_ylim(floor - 0.45, top + 0.05)
    axes.set_xlim(-0.6, len(ORDER) - 0.4)
    if relative:
        axes.axhline(0, color=MUTED, linewidth=0.6, linestyle="--", zorder=0)
    axes.set_ylabel("tokens / model median" if relative else "output tokens",
                    color=MUTED, fontsize=8)
    axes.tick_params(colors=MUTED, labelsize=7, length=0)
    axes.grid(axis="y", color=MUTED, alpha=0.2, linewidth=0.5)
    axes.set_axisbelow(True)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(MUTED)

    handles = [plt.Rectangle((0, 0), 1, 1, color=c, alpha=0.55) for c in (RIGHT, WRONG)]
    axes.legend(handles, ["correct", "incorrect"], loc="lower left",
                bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=7,
                labelcolor=INK, handlelength=1, borderaxespad=0.1)
    if title:
        axes.set_title(title, loc="right", color=INK, fontsize=8)

    figure.tight_layout(pad=0.3)
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, facecolor=SURFACE)
    plt.close(figure)


def summary(df: pd.DataFrame) -> pd.DataFrame:
    """Return each model's answers and median tokens, right and wrong."""
    table = df.pivot_table(index="model", columns="correct", values="tokens",
                           aggfunc=["size", "median"])
    table.columns = [f"{'n' if stat == 'size' else 'median'} "
                     f"{'right' if correct else 'wrong'}"
                     for stat, correct in table.columns]
    table.loc["(pooled)"] = [
        (df["correct"] == c).sum() if col.startswith("n")
        else df.loc[df["correct"] == c, "tokens"].median()
        for col in table.columns
        for c in [1 if col.endswith("right") else 0]
    ]
    return table


def compact(tokens: float) -> str:
    """Return a count of tokens briefly: 873 as is, 2,559 as 2.6k, 22,444 as 22k.

    Thousands are given to a tenth below ten thousand and whole above it,
    so that no cell is wider than four characters and a table of many
    tens of thousands still fits the page.
    """
    if tokens < 1000:
        return f"{tokens:.0f}"
    if round(tokens / 1000, 1) < 10:
        return f"{tokens / 1000:.1f}k"
    return f"{tokens / 1000:.0f}k"


def ranking() -> list[str]:
    """Return the models best first, in the order of the overall heatmap.

    That is the order of 01-reb-analyse.py's score-heatmap-overall.pdf,
    by accuracy summed over the experiments it draws, which are more than
    those drawn here.
    """
    results = {name: analyse.experiment(name) for name in analyse.EXPERIMENTS}
    return list(reversed(analyse.overall_accuracy(results).index))


def latex(df: pd.DataFrame, models: list[str], scope: str, label: str) -> str:
    """Return the median tokens by model, direction and rightness as LaTeX.

    The table spans both columns of the page, a row for each model and a
    pair of columns for each direction, the right answers' median (C) then
    the wrong answers' (I). The models are in the order given, any not in
    it after them. The caption says the answers are from scope, a phrase
    such as "the DecompSR experiment", and the table is labelled label.
    """
    stats = df.groupby(["model", "expected", "correct"])["tokens"].agg(
        ["median", "size"])

    def cell(model: str, direction: str, correct: int) -> str:
        if (model, direction, correct) not in stats.index:
            return "--"
        median, size = stats.loc[(model, direction, correct)]
        text = compact(median)
        return text if size >= MANY else rf"\textcolor{{gray}}{{{text}}}"

    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\footnotesize",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular}{l" + "rr" * len(ORDER) + "}",
        r"\toprule",
        " & ".join([""] + [rf"\multicolumn{{2}}{{c}}{{{RELATIVE_TERM[d]}}}"
                           for d in ORDER]) + r" \\",
        " ".join(rf"\cmidrule(lr){{{2 + 2 * i}-{3 + 2 * i}}}"
                 for i in range(len(ORDER))),
        " & ".join(["model"] + ["C", "I"] * len(ORDER)) + r" \\",
        r"\midrule",
    ]
    present = set(df["model"])
    ordered = [m for m in models if m in present]
    ordered += sorted(present - set(ordered))
    for model in ordered:
        cells = [cell(model, d, c) for d in ORDER for c in (1, 0)]
        lines.append(" & ".join([model] + cells) + r" \\")
    lines += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\caption{Median output tokens, reasoning included, of each model's"
        r" correct (C) and incorrect (I) answers, by the direction of the"
        rf" correct answer, in {scope}. Medians of fewer than"
        rf" {MANY} answers are grey; -- marks none.}}",
        rf"\label{{{label}}}",
        r"\end{table*}",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0],
        description="Draw the tokens of right and wrong answers by direction.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=FIGURES,
        help="the directory to write the figures to",
    )
    args = parser.parse_args(argv[1:])

    models = ranking()
    frames = []
    for name, form in EXPERIMENTS.items():
        df = experiment(name)
        frames.append(df)
        print(f"== {name}")
        print(summary(df).to_string(float_format="{:.0f}".format))
        print()
        for suffix, relative in (("", False), ("-relative", True)):
            path = args.output / f"token-violins-{form}{suffix}.pdf"
            draw(df, path, analyse.FORMS[name], relative)
            print(f"Wrote {path}")
        path = args.output / f"token-medians-{form}.tex"
        path.write_text(latex(df, models,
                              f"the {analyse.FORMS[name]} experiment",
                              f"tab:token-medians-{form}"))
        print(f"Wrote {path}")
        print()

    combined = pd.concat(frames, ignore_index=True)
    print("== all five experiments")
    print(summary(combined).to_string(float_format="{:.0f}".format))
    for suffix, relative in (("", False), ("-relative", True)):
        path = args.output / f"token-violins-combined{suffix}.pdf"
        draw(combined, path, "All forms", relative)
        print(f"Wrote {path}")
    path = args.output / "token-medians.tex"
    path.write_text(latex(
        combined, models,
        "the DecompSR, Cardinal Directions, PNG, SVG and ASCII experiments"
        " together",
        "tab:token-medians"))
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
