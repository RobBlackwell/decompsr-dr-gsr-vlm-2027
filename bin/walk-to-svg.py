#!/usr/bin/env python3
"""Draw a labelled walk as a plain SVG diagram.

Read one labelled walk (a JSON object, as emitted by label-walks.py) and
write it as an SVG meant to be read as text as easily as it is viewed:
each point is a filled circle with its label inside, each step a straight
line between the centres of the points it joins, and nothing else. Every
coordinate is a whole number, the points lying on a grid of SPACING units,
with y growing downwards as in all SVG, so a point drawn above another has
the smaller cy.

The lines are drawn first, so the circles sit on top of their ends. Each
point is a group whose id is its label, holding its circle and its text;
the styling is set once, on the group of lines and the group of points.

Given a seed, the input is a story (as emitted by make-stories.py) rather
than a bare walk, and the diagram is written in the order the story is told
in once its clauses are shuffled with that seed, as render.py's shuffle
filter shuffles them: a line per clause, in the shuffled order, and the
points in the order the shuffled story first names them. Without a seed the
diagram follows the walk, step by step, so that it can be read off as a
chain; with the seed a template shuffles a story by, it gives no more away
than the story does.

Given a run and a size, only the run-th run of that many steps is drawn,
counting the steps in the order they are told: the walk's own order without
a seed, and the story's shuffled order with one. The diagram is then framed
around the points those steps join and no others, so that a story can be
drawn across several diagrams, a run of its clauses to each.
"""

import argparse
import hashlib
import json
import random
import sys
from xml.sax.saxutils import escape, quoteattr

SPACING = 100   # distance between neighbouring grid points
RADIUS = 30     # radius of a point's circle
MARGIN = 50     # space around the outermost circles
FONT_SIZE = 16
NODE_COLOUR = "#ff9f00"
EDGE_COLOUR = "#ff8c00"


def shuffle(value, seed) -> list:
    """Return the items in a random order, fixed by the given seed.

    This is render.py's shuffle filter, and must stay so: a story shuffled
    here is to come out in the same order as it does from a template.
    """
    items = list(value)
    key = json.dumps([seed, items], sort_keys=True, default=str)
    random.Random(hashlib.sha256(key.encode()).digest()).shuffle(items)
    return items


def told(walk: dict, seed=None) -> list[tuple[tuple, tuple]]:
    """Return the walk's steps in the order they are told.

    Each step is given twice over: as the pair of points it goes from and
    to, which its line is drawn between, and as the same pair in the order
    it names them, which its points are placed in. Without a seed the steps
    are told as walked, each naming its points from first to last. With one
    they are told as the story is: each clause of the story tells one step,
    the i-th clause the i-th step, so shuffling the clauses shuffles the
    steps with them, and each step names its points in the order its clause
    does.
    """
    points = walk["points"]
    steps = list(zip(points, points[1:]))
    if seed is None:
        return [(step, step) for step in steps]
    by_clause = dict(zip(walk["story"], steps))
    return [
        (by_clause[clause],
         tuple(sorted(by_clause[clause], key=lambda p: clause.find(p["label"]))))
        for clause in shuffle(walk["story"], seed)
    ]


def svg(walk: dict, seed=None, run=None, size=None) -> str:
    """Return the SVG diagram of a labelled walk, told as shuffled by seed.

    Given a run and a size, only the run-th run of size steps is drawn.
    """
    told_steps = told(walk, seed)
    if run is not None:
        told_steps = told_steps[(run - 1) * size:run * size]
        if run < 1 or not told_steps:
            raise ValueError(f"the walk has no run {run} of {size} steps")
    steps = [step for step, _ in told_steps]
    points = order = [p for _, named in told_steps for p in named]
    left = min(p["x"] for p in points)
    top = max(p["y"] for p in points)

    def centre(p: dict) -> tuple[int, int]:
        return (MARGIN + RADIUS + (p["x"] - left) * SPACING,
                MARGIN + RADIUS + (top - p["y"]) * SPACING)

    width = 2 * (MARGIN + RADIUS) + (max(p["x"] for p in points) - left) * SPACING
    height = 2 * (MARGIN + RADIUS) + (top - min(p["y"] for p in points)) * SPACING

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">',
        f'  <rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'  <g id="edges" stroke="{EDGE_COLOUR}" stroke-width="2">',
    ]
    for a, b in steps:
        (x1, y1), (x2, y2) = centre(a), centre(b)
        lines.append(f'    <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>')
    lines += [
        "  </g>",
        f'  <g id="nodes" fill="{NODE_COLOUR}" font-family="sans-serif" '
        f'font-size="{FONT_SIZE}" font-weight="bold" text-anchor="middle" '
        'dominant-baseline="central">',
    ]
    seen = set()
    for p in order:
        if p["label"] in seen:
            continue
        seen.add(p["label"])
        x, y = centre(p)
        lines += [
            f"    <g id={quoteattr(p['label'])}>",
            f'      <circle cx="{x}" cy="{y}" r="{RADIUS}"/>',
            f'      <text x="{x}" y="{y}" fill="#000000">{escape(p["label"])}</text>',
            "    </g>",
        ]
    lines += ["  </g>", "</svg>"]
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0], description="Draw a labelled walk as a plain SVG diagram."
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=argparse.FileType("r"),
        default=sys.stdin,
        help="JSON file of one labelled walk (default: stdin)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="draw the input, a story, in the order its clauses are told "
        "in when shuffled with this seed (default: the walk's own order)",
    )
    parser.add_argument(
        "--run",
        type=int,
        help="draw only the run-th run of --size steps, counted from 1 in "
        "the order the steps are told (default: every step)",
    )
    parser.add_argument(
        "--size",
        type=int,
        help="the number of steps in a run (required with --run)",
    )
    args = parser.parse_args(argv[1:])
    if (args.run is None) != (args.size is None):
        parser.error("--run and --size go together")

    with args.input as text:
        sys.stdout.write(
            svg(json.loads(text.read()), args.seed, args.run, args.size)
        )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
