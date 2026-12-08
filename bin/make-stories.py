#!/usr/bin/env python3
"""Turn labelled walks into stories.

Read labelled walks (one JSON object per line, as emitted by label-walks.py)
and add a story attribute to each: the list of directional clauses describing
the walk, one clause per step. A step from B at (0, 0) to A at (0, 1) becomes
"A is to the north of B", a step from B at (0, 1) to A at (1, 2) becomes
"A is to the north-east of B", and so on for the eight King's move
directions.

Also add an answer attribute: the direction of the walk's end point from its
start point, in the same terms and by the same rule as a single step, so a
walk from B at (0, 0) to A at (3, 1) is answered "north-east". This is the
relation a reader has to compose out of the whole story.

The styles themselves are not written here: they are read from
etc/templates.toml, so that a style can be reworded, or a new one added,
without touching this program.

A style may give a direction several wordings rather than one, as a list of
clause templates; one of them is then drawn at random per step, so that a
story reads as a person would tell it and not as a form letter. The draws
are made from a seeded generator, so the same input and the same seed give
the same stories.
"""

import argparse
import json
import random
import sys
import tomllib
from pathlib import Path

# The seed the wordings are drawn with unless --seed says otherwise, so that
# a run is reproducible by default.
SEED = 0

# The styles, as read from the templates file: per style, the direction term
# and the clause template for each (sign of dx, sign of dy) step.
TEMPLATES = Path(__file__).resolve().parent.parent / "etc" / "templates.toml"


def parse_offset(key: str) -> tuple[int, int]:
    """Return the (dx, dy) offset a templates file writes as "dx,dy"."""
    dx, dy = key.split(",")
    return int(dx), int(dy)


def load(path: Path) -> dict:
    """Return the styles read from a templates file.

    TOML has no tuples, and no keys but strings, so a file keys its terms and
    its clauses by "dx,dy" -- "0,1", "-1,1" -- and those keys become here the
    offset pairs the rest of the program indexes by. A style's other tables
    are keyed by nothing of the sort, and are left as they are read.
    """
    with path.open("rb") as templates:
        styles = tomllib.load(templates)
    return {
        style: {
            kind: (
                {parse_offset(key): wording for key, wording in table.items()}
                if kind in ("terms", "clauses")
                else table
            )
            for kind, table in tables.items()
        }
        for style, tables in styles.items()
    }


STYLES = load(TEMPLATES)


def sign(n: int) -> int:
    return (n > 0) - (n < 0)


def offset(start: dict, end: dict) -> tuple[int, int]:
    """Return the step from start to end, as the signs of the differences.

    Only the signs count, so any point up and to the right of another is
    north-east of it, however far up or right it lies.
    """
    return sign(end["x"] - start["x"]), sign(end["y"] - start["y"])


def wording(kind: str, start: dict, end: dict, style: str) -> str:
    """Return the style's "terms" or "clauses" entry for the step's offset."""
    try:
        return STYLES[style][kind][offset(start, end)]
    except KeyError:
        raise ValueError(
            f"no direction from ({start['x']}, {start['y']}) "
            f"to ({end['x']}, {end['y']})"
        ) from None


def direction(start: dict, end: dict, style: str) -> str:
    """Return the direction of end from start, in the given style."""
    return wording("terms", start, end, style)


def clause(start: dict, end: dict, style: str) -> str:
    """Return the clause for a single step, worded as the style words it.

    A style gives a direction either one wording or a list of them; where it
    gives a list, one of the wordings is drawn at random.
    """
    template = wording("clauses", start, end, style)
    if not isinstance(template, str):
        template = random.choice(template)
    return template.format(start=start["label"], end=end["label"])


def tell(walk: dict, style: str) -> dict:
    """Return the walk with story and answer attributes added.

    The story is a clause per step; the answer is the direction of the walk's
    end point from its start point.
    """
    walk["story"] = [
        clause(start, end, style)
        for start, end in zip(walk["points"], walk["points"][1:])
    ]
    walk["answer"] = direction(walk["start"], walk["end"], style)
    return walk


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0], description="Turn labelled walks into stories."
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=argparse.FileType("r"),
        default=sys.stdin,
        help="JSONL file of labelled walks (default: stdin)",
    )
    parser.add_argument(
        "--style",
        choices=list(STYLES),
        default="cardinal",
        help="frame of reference for the direction terms (default: cardinal)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=SEED,
        help=f"seed the wordings are drawn with (default: {SEED})",
    )
    args = parser.parse_args(argv[1:])
    random.seed(args.seed)

    with args.input as lines:
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                walk = tell(json.loads(line), args.style)
            except ValueError as complaint:
                print(f"{parser.prog}: {complaint}", file=sys.stderr)
                return 1
            print(json.dumps(walk))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
