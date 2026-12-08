#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas"]
# ///
"""Total what the paper's experiments cost, by model and by experiment.

Every answers.jsonl under data/raw is handed to golem's costs.py
(~/git/golem/costs.py), which sums the token usage each provider reported
and prices it against golem's etc/models.yaml. costs.py needs PyYAML, so it
is run by uv with PyYAML added. Two kinds of run are left out: the fm runs,
which used Apple's on-device model and so cost nothing, and any answers.jsonl
that is empty, such as png-0-shot's for DeepSeek, which cannot read images.

The agentic runs, whose model folders start with claude-code or agy, are
priced too, since they were paid for, but are totalled apart from the rest,
as the paper leaves them out of every figure. claude-code-program made no
calls of its own and costs nothing.

Wherever a run reports what it was charged, as OpenRouter does for each
request and Claude Code for each run, costs.py takes that over a price
derived from tokens. Only the Gemini runs, which went to Google directly,
are priced from tokens at etc/models.yaml's list prices.

Prints a table of cost in US dollars, a row for each model and a column for
each experiment, with totals; --jsonl prints costs.py's own lines instead.
It also writes a LaTeX table of each model's total cost over every
experiment, dearest first, with their sum beneath, for the paper. The
agentic runs are left out of it, as they are of the figures.

Written to reports/figures/costs.tex.
"""

import argparse
import io
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "reports" / "figures"
GOLEM = Path.home() / "git" / "golem"
AGENTIC = ("claude-code", "agy")


def answer_files():
    """Every non-empty answers.jsonl under data/raw, bar the fm runs."""
    return [
        f
        for f in sorted(RAW.glob("*/*/answers.jsonl"))
        if f.parent.name != "fm" and f.stat().st_size > 0
    ]


def run_costs():
    """Return costs.py's output, a JSON line for each answers.jsonl.

    costs.py warns on stderr of any model it has no price for, which would
    otherwise be counted as costing nothing, so its stderr is passed on.
    """
    out = subprocess.run(
        ["uv", "run", "--no-project", "--with", "pyyaml", "python",
         str(GOLEM / "costs.py"), *map(str, answer_files())],
        check=True,
        capture_output=True,
        text=True,
    )
    sys.stderr.write(out.stderr)
    return out.stdout


def costs():
    """Return a row for each answers.jsonl priced, with its total_cost.

    label is the model's folder and experiment its experiment's; agentic is
    whether the run was one of the agentic ones.
    """
    table = pd.read_json(io.StringIO(run_costs()), lines=True)
    table["agentic"] = table["label"].str.startswith(AGENTIC)
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--jsonl", action="store_true", help="print costs.py's output as is"
    )
    parser.add_argument("--out", type=Path, default=OUT / "costs.tex")
    args = parser.parse_args()

    if args.jsonl:
        sys.stdout.write(run_costs())
        return

    priced = costs()

    for agentic, title in ((False, "Models"), (True, "Agentic runs")):
        part = priced[priced["agentic"] == agentic]
        if part.empty:
            continue
        table = part.pivot_table(
            index="label",
            columns="experiment",
            values="total_cost",
            aggfunc="sum",
            margins=True,
            margins_name="total",
        )
        print(f"{title} (US$)\n")
        print(table.round(2).to_string(na_rep="-"))
        print()

    print(f"Grand total: ${priced['total_cost'].sum():.2f}")

    models = priced[~priced["agentic"]]
    args.out.write_text(latex(models.groupby("label")["total_cost"].sum()))
    print(f"Wrote {args.out}")


def latex(totals):
    """A booktabs table of each model's cost, dearest first, and their sum."""
    rows = [
        rf"{label} & {cost:.2f} \\"
        for label, cost in totals.sort_values(ascending=False).items()
    ]
    return "\n".join(
        [
            r"\begin{table}[t]",
            r"\centering",
            r"\begin{tabular}{lr}",
            r"\toprule",
            r"Model & Cost (US\$) \\",
            r"\midrule",
            *rows,
            r"\midrule",
            rf"Total & {totals.sum():.2f} \\",
            r"\bottomrule",
            r"\end{tabular}",
            r"\caption{What each model cost over every experiment. Gemini"
            r" models were priced from their token counts at list prices;"
            r" the rest are what OpenRouter charged.}",
            r"\label{tab:costs}",
            r"\end{table}",
            "",
        ]
    )


if __name__ == "__main__":
    main()
