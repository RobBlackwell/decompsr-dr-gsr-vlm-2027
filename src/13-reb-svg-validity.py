#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pandas"]
# ///
"""Count how many of the 110 questions each model drew a valid SVG for.

Also count how many of those diagrams carry every label of the question.

In cardinal-0-shot-shuffled-dr a model is asked to draw the walk as SVG
before it answers, replying with a JSON object of a diagram and an answer.
Here a diagram is judged only on whether it is a viable SVG file -- XML
that parses, with an svg element at its root -- and not on whether it
draws the walk rightly.

A diagram is looked for wherever the model put it. bin/extract-svgs.py,
which writes the images/ folders, takes only a reply that is wholly JSON,
perhaps in a code fence; many models reason in prose first and give the
JSON after, and a few break the JSON itself, and their diagrams are no
less drawn for that. So the diagram is taken, in order of preference,
from the reply parsed as bin/extract-svgs.py parses it, from the first
JSON object in the reply holding a diagram, and lastly from the reply's
text from <svg to </svg>, undoing JSON string escapes where the raw text
will not parse.

Every question counts, as in the scoring, with one answer to each, the
first repeat; a question never answered, or answered with nothing,
counts as having no diagram. Each question falls into one of four
outcomes:

- valid: an SVG that parses as XML with an svg root element;
- invalid: SVG markup that does not parse, most often cut off by the
  model running out of tokens;
- no svg: a reply holding no SVG at all;
- no reply: no answer, or an empty one.

A valid diagram need not be a viable one, so as a rough check of
viability its labels are compared with the question's. A question tells
a walk of k hops as k clauses, "MJM is one square south-east of DBN",
naming the k + 1 squares of the walk by three-letter labels. A label
counts as present if it is written in the diagram's text -- the text of
its elements other than style and script, which is what a viewer sees --
as a word of its own, so that GNI is found in "GNI (0, 0)" but not in
GNIX. A diagram can hold every label and still place them wrongly, and
a model may draw a walk faithfully without naming every square, so this
is a sign of viability, not a proof.

A table is printed of these counts by model, ranked by all labels, with
columns besides for the valid diagrams bin/extract-svgs.py would also
have found (strict),
for those lacking the SVG namespace, which parse but which a browser shown
the file alone will not draw (no xmlns), for the valid diagrams holding
every label of their question (all labels), and for the share of their
questions' labels the valid diagrams hold on average (labels %). Two
more tables give, by hop count k and out of ten, the valid diagrams and
those holding every label. Model folders of the agentic runs are left
out, as in every figure.
"""

import argparse
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
EXPERIMENT = "cardinal-0-shot-shuffled-dr"

# The models whose names begin with these are left out, as in every figure:
# the agentic runs, agy and Claude Code.
EXCLUDED = ("agy", "claude-code")

SVG_NAMESPACE = "http://www.w3.org/2000/svg"

# SVG markup in a reply, from its opening tag to its closing one if it has
# one, and to the end of the reply if it was cut off.
MARKUP = re.compile(r"<svg\b.*?(?:</svg\s*>|\Z)", re.DOTALL)

OUTCOMES = ["valid", "invalid", "no svg", "no reply"]

# A clause of a story, naming two squares by their labels, and a label
# standing as a word of its own in a diagram's text.
CLAUSE = re.compile(r"^([A-Z]{3}) is .* of ([A-Z]{3})$", re.MULTILINE)
LABEL = re.compile(r"(?<![A-Za-z])[A-Z]{3}(?![A-Za-z])")

# The elements whose text is not drawn.
UNSEEN = {"style", "script"}


def load(name: str, path: Path):
    """Load a script whose name Python cannot import."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The reading of a reply and its strict parsing come from the extractor
# that writes the images/ folders, so that the two agree where they overlap.
extract = load("extract", ROOT / "bin" / "extract-svgs.py")


def read_jsonl(path: Path) -> list[dict]:
    """Return the objects read from a JSONL file, one per non-blank line."""
    with path.open() as lines:
        return [json.loads(line) for line in lines if line.strip()]


def embedded(text: str) -> str | None:
    """Return the diagram of the first JSON object in a text holding one.

    Each opening brace is tried as the start of an object in turn, so that
    an object after prose, or in a fence with words around it, is found.
    """
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            reply, _ = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        if isinstance(reply, dict):
            diagram = reply.get(extract.DIAGRAM)
            if isinstance(diagram, str) and diagram.strip():
                return diagram
    return None


def unescaped(markup: str) -> str | None:
    """Return markup with JSON string escapes undone, or None if they will not undo."""
    try:
        return json.loads(f'"{markup}"')
    except ValueError:
        return None


def valid(markup: str) -> bool:
    """Return whether markup parses as XML with an svg root element."""
    try:
        root = ElementTree.fromstring(markup.strip())
    except ElementTree.ParseError:
        return False
    return root.tag in ("svg", f"{{{SVG_NAMESPACE}}}svg")


def namespaced(markup: str) -> bool:
    """Return whether valid markup's root is in the SVG namespace."""
    return ElementTree.fromstring(markup.strip()).tag == f"{{{SVG_NAMESPACE}}}svg"


def labels(question: str) -> set[str]:
    """Return the labels of the squares a question's story names."""
    return {label for pair in CLAUSE.findall(question) for label in pair}


def drawn(markup: str) -> set[str]:
    """Return the labels written in valid markup's visible text.

    The text of an element is its own unless it is a style or script
    element; the text after an element, its tail, belongs to its parent
    and so is always kept.
    """
    words = set()
    for element in ElementTree.fromstring(markup.strip()).iter():
        tag = element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""
        for text in (element.text if tag not in UNSEEN else None, element.tail):
            if text:
                words.update(LABEL.findall(text))
    return words


def judge(answer: dict | None, wanted: set[str]) -> dict:
    """Return the outcome for one answer and what its diagram holds.

    Besides the outcome, whether a valid diagram was strict and
    namespaced, and how many of the wanted labels it holds.
    """
    missing = {"strict": False, "xmlns": False, "found": 0}
    texts = extract.content(answer) if answer else []
    if not texts:
        return {"outcome": "no reply", **missing}

    strict = extract.diagrams(answer)
    candidates = list(strict)
    for text in texts:
        diagram = embedded(text)
        if diagram:
            candidates.append(diagram)
        for markup in MARKUP.findall(text):
            candidates.append(markup)
            if (plain := unescaped(markup)) is not None:
                candidates.append(plain)

    for markup in candidates:
        if valid(markup):
            return {
                "outcome": "valid",
                "strict": any(markup == diagram for diagram in strict),
                "xmlns": namespaced(markup),
                "found": len(wanted & drawn(markup)),
            }
    if any("<svg" in markup for markup in candidates):
        return {"outcome": "invalid", **missing}
    return {"outcome": "no svg", **missing}


def judged(model: Path, questions: list[dict]) -> pd.DataFrame:
    """Return every question with the outcome of the model's diagram for it.

    Answers are reduced to one per question, the first repeat.
    """
    first = {}
    path = model / "answers.jsonl"
    answers = read_jsonl(path) if path.exists() else []
    for answer in sorted(answers, key=lambda a: a.get("repeat") or 0):
        first.setdefault(answer.get("id"), answer)
    rows = []
    for q in questions:
        wanted = labels(q["question"])
        rows.append({
            "id": q["id"],
            "length": q["length"],
            "labels": len(wanted),
            **judge(first.get(q["id"]), wanted),
        })
    table = pd.DataFrame(rows)
    table["complete"] = (table["outcome"] == "valid") & (
        table["found"] == table["labels"]
    )
    return table


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0],
        description="Count the valid SVG diagrams each model drew.",
    )
    parser.add_argument(
        "--experiment",
        default=EXPERIMENT,
        help=f"the experiment under data/raw (default: {EXPERIMENT})",
    )
    args = parser.parse_args(argv[1:])

    folder = RAW / args.experiment
    questions = read_jsonl(folder / "questions.jsonl")
    unlabelled = [q["id"] for q in questions if not labels(q["question"])]
    if unlabelled:
        print(f"{folder}: no labels found in questions {unlabelled}",
              file=sys.stderr)
        return 1
    models = sorted(
        path for path in folder.iterdir()
        if path.is_dir() and not path.name.startswith(EXCLUDED)
        and (path / "answers.jsonl").exists()
    )
    if not models:
        print(f"{folder}: no model answers found", file=sys.stderr)
        return 1

    summary, by_k, complete_by_k = {}, {}, {}
    for model in models:
        table = judged(model, questions)
        counts = table["outcome"].value_counts().reindex(OUTCOMES, fill_value=0)
        valid_rows = table[table["outcome"] == "valid"]
        summary[model.name] = {
            **counts.to_dict(),
            "strict": int(valid_rows["strict"].sum()),
            "no xmlns": int((~valid_rows["xmlns"]).sum()),
            "all labels": int(table["complete"].sum()),
            "labels %": round(
                100 * (valid_rows["found"] / valid_rows["labels"]).mean(), 1
            ) if len(valid_rows) else float("nan"),
        }
        by_k[model.name] = (
            table.assign(valid=table["outcome"] == "valid")
            .groupby("length")["valid"].sum()
        )
        complete_by_k[model.name] = table.groupby("length")["complete"].sum()

    total = len(questions)
    # Built from rows, the table is all floats for the sake of labels %;
    # the counts are put back to whole numbers.
    summary = pd.DataFrame(summary).T.sort_values("all labels", ascending=False)
    summary = summary.astype({column: int for column in summary.columns
                              if column != "labels %"})
    summary.index.name = "model"
    summary.insert(1, "of", f"/{total}")
    print(f"Valid SVG diagrams in {args.experiment}, out of {total} questions:\n")
    print(summary.to_string())

    for title, counts in [
        ("Valid SVG diagrams by k, out of ten:", by_k),
        ("Valid SVG diagrams holding every label, by k, out of ten:",
         complete_by_k),
    ]:
        counts = pd.DataFrame(counts).T.loc[summary.index].astype(int)
        counts.index.name = "model"
        counts.columns.name = "k"
        print(f"\n{title}\n")
        print(counts.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
