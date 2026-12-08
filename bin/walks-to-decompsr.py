#!/usr/bin/env python3
"""Turn labelled walks into decompSR records, for draw_diagrams.py to draw.

Read labelled walks (one JSON object per line, as emitted by label-walks.py)
and write each as a record of the decompSR solo-texto jsonl format: one
clean, unshuffled story of the walk, its points placed at their (x, y).

draw_diagrams.py knows an entity only by a name of the form X[A-Z0-9]+, so
a point labelled ABC is named XABC in the record, and the record's
node_mapping maps XABC back to ABC: drawn with --version V2, the diagrams
show the walk's own labels. Each step from B to A is told as a line naming
A then B, which draw_diagrams.py draws as an edge from A to B, and the
question asks for the relation of the walk's end point to its start point.

Given a seed, the input is a story (as emitted by make-stories.py) rather
than a bare walk, and its steps are told in the order the story tells them
once its clauses are shuffled with that seed, as render.py's shuffle filter
shuffles them. Given a run and a size, only the run-th run of that many
steps is kept, counting the steps in the order they are told, and with them
only the points they join: with a seed the steps of a run need not be
neighbours in the walk, so the record's story need not be a chain.
"""

import argparse
import hashlib
import json
import random
import sys


def name(point: dict) -> str:
    """Return the decompSR entity name of a labelled point."""
    return "X" + point["label"]


def shuffle(value, seed) -> list:
    """Return the items in a random order, fixed by the given seed.

    This is render.py's shuffle filter, and must stay so: a story shuffled
    here is to come out in the same order as it does from a template.
    """
    items = list(value)
    key = json.dumps([seed, items], sort_keys=True, default=str)
    random.Random(hashlib.sha256(key.encode()).digest()).shuffle(items)
    return items


def told(walk: dict, seed=None) -> list[tuple[dict, dict]]:
    """Return the walk's steps, as (from, to) pairs, in the order they are told.

    Without a seed the steps are told as walked. With one they are told as
    the story is: the i-th clause of the story tells the i-th step, so
    shuffling the clauses shuffles the steps with them.
    """
    points = walk["points"]
    steps = list(zip(points, points[1:]))
    if seed is None:
        return steps
    by_clause = dict(zip(walk["story"], steps))
    return [by_clause[clause] for clause in shuffle(walk["story"], seed)]


def record(walk: dict, seed=None, run=None, size=None) -> dict:
    """Return the decompSR record of a labelled walk, told as shuffled by seed.

    Given a run and a size, only the run-th run of size steps is kept.
    """
    steps = told(walk, seed)
    if run is not None:
        steps = steps[(run - 1) * size:run * size]
        if run < 1 or not steps:
            raise ValueError(f"the walk has no run {run} of {size} steps")
    points = list({name(p): p for step in steps for p in step}.values())
    story_id = f"walk-{walk['walk']}"
    return {
        "ID": story_id,
        "data": "\n".join(
            f"{i} {name(end)} is next to {name(start)}."
            for i, (start, end) in enumerate(steps, 1)
        ),
        "question": f"What is the relation of the agent {name(walk['end'])} "
        f"to the agent {name(walk['start'])}?",
        "original": {name(point): [point["x"], point["y"]] for point in points},
        "node_mapping": {name(point): point["label"] for point in points},
        "nhop": walk["length"],
        "clean": True,
        "shuffled": False,
        "foto_id": story_id,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0], description="Turn labelled walks into decompSR records."
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=argparse.FileType("r"),
        default=sys.stdin,
        help="JSONL file of labelled walks (default: stdin)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="tell each input, a story, in the order its clauses are told "
        "in when shuffled with this seed (default: the walk's own order)",
    )
    parser.add_argument(
        "--run",
        type=int,
        help="keep only the run-th run of --size steps, counted from 1 in "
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

    with args.input as lines:
        for line in lines:
            line = line.strip()
            if not line:
                continue
            print(json.dumps(
                record(json.loads(line), args.seed, args.run, args.size)
            ))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
