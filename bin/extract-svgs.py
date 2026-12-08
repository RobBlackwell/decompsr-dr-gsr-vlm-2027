#!/usr/bin/env python3
"""Extract the SVG diagrams from a JSONL file of answers.

A text model asked to draw returns the diagram as SVG source inside its
answer, so the drawings are not viewable until they are written back out
as files. Each diagram is named for the id of the question that produced
it -- 1.svg is the diagram answering question 1 -- so a diagram can be
matched back to its question the same way an answer can.

An answer may carry more than one diagram, and a question may be asked
more than once; the extra diagrams are distinguished by suffixes,
1-2.svg for the second diagram of an answer and 1r1.svg for the answer
to the first repeat, so that the common case of one diagram per question
keeps the plain name.
"""

import argparse
import json
import re
import sys
from pathlib import Path

SUFFIX = ".svg"

# The field of the answer object holding the SVG source. The prompt asks
# for a JSON reply of a diagram and an answer; this is the diagram.
DIAGRAM = "diagram"

# A model often wraps its JSON reply in a Markdown code fence, which has
# to come off before the reply will parse.
FENCE = re.compile(r"\A\s*```[^\n]*\n(?P<body>.*?)\n?```\s*\Z", re.DOTALL)


def content(answer: dict) -> list[str]:
    """Return the reply text of each choice of an answer.

    The response is whatever the provider returned, so a reply is found
    under choices for an OpenAI-shaped provider and under candidates for
    Gemini. A Gemini candidate is split into parts, of which the thought
    parts are the model reasoning rather than its reply.
    """
    response = answer.get("response") or {}
    texts = [
        (choice.get("message") or {}).get("content")
        for choice in response.get("choices") or []
    ]
    for candidate in response.get("candidates") or []:
        parts = (candidate.get("content") or {}).get("parts") or []
        texts += [
            part.get("text") for part in parts if not part.get("thought")
        ]
    return [text for text in texts if text]


def diagrams(answer: dict) -> list[str]:
    """Return the non-empty SVG diagrams of an answer, in the order given.

    A reply that does not parse as JSON, or that carries no diagram, or
    whose diagram is empty, yields nothing; the caller reports it.
    """
    found = []
    for text in content(answer):
        fenced = FENCE.match(text)
        try:
            reply = json.loads(fenced.group("body") if fenced else text)
        except ValueError:
            continue
        if isinstance(reply, dict):
            diagram = reply.get(DIAGRAM)
            if isinstance(diagram, str) and diagram.strip():
                found.append(diagram)
    return found


def name(answer: dict, index: int, count: int) -> str:
    """Return the file name for one diagram of an answer.

    The id alone when the answer is the only one for its question and
    holds the only diagram, qualified by the repeat and the position of
    the diagram within the answer otherwise.
    """
    stem = str(answer.get("id"))
    repeat = answer.get("repeat") or 0
    if repeat:
        stem += f"r{repeat}"
    if count > 1:
        stem += f"-{index + 1}"
    return stem


def extract(path: Path, output: Path) -> int:
    """Write the diagrams of a JSONL answers file to the output directory.

    Return the number of diagrams written.
    """
    output.mkdir(parents=True, exist_ok=True)
    written = 0
    with path.open() as lines:
        for number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            answer = json.loads(line)
            found = diagrams(answer)
            if not found:
                print(f"{path}:{number}: no diagram in answer", file=sys.stderr)
                continue
            for index, diagram in enumerate(found):
                target = output / (name(answer, index, len(found)) + SUFFIX)
                target.write_text(diagram)
                written += 1
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path, help="a JSONL file of answers")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("."),
        help="the directory to write the diagrams to (default: .)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="report what was written"
    )
    arguments = parser.parse_args(argv)

    written = extract(arguments.answers, arguments.output)
    if arguments.verbose:
        print(f"{written} diagrams written to {arguments.output}", file=sys.stderr)
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
