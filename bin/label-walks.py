#!/usr/bin/env python3
"""Label the points of the walks in a JSONL file.

Read walks (one JSON object per line, as emitted by walks.py) and give every
unique point of a walk a unique three-letter label drawn at random from all of
AAA ... ZZZ, so a walk may use e.g. XIK, ABC and WEF. Labels are not handed out
in the order the points are visited. Repeated points in a walk share a label.
"""

import argparse
import json
import random
import sys


LABEL_LENGTH = 3


def label(i):
    """Return the i-th label (0-based): 0 -> AAA, 25 -> AAZ, 26 -> ABA, ..."""
    if not 0 <= i < 26**LABEL_LENGTH:
        raise ValueError(f"no {LABEL_LENGTH}-letter label for index {i}")
    s = ""
    for _ in range(LABEL_LENGTH):
        i, r = divmod(i, 26)
        s = chr(ord("A") + r) + s
    return s


def label_walk(walk: dict) -> dict:
    """Return the walk with a label attribute added to each of its points.

    The start and end points are labelled to match their entry in points.
    """
    labels: dict[tuple[int, int], str] = {}
    for point in walk["points"]:
        labels.setdefault((point["x"], point["y"]), None)

    if len(labels) > 26**LABEL_LENGTH:
        raise ValueError(f"too many points for {LABEL_LENGTH}-letter labels")
    chosen = [label(i) for i in random.sample(range(26**LABEL_LENGTH), len(labels))]
    labels = dict(zip(labels, chosen))

    for key in ("start", "end"):
        point = walk.get(key)
        if point is not None:
            point["label"] = labels[(point["x"], point["y"])]
    for point in walk["points"]:
        point["label"] = labels[(point["x"], point["y"])]
    return walk


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0], description="Label the points of self-avoiding King's walks."
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=argparse.FileType("r"),
        default=sys.stdin,
        help="JSONL file of walks (default: stdin)",
    )
    parser.add_argument(
        "--seed", type=int, default=None, help="random seed for reproducible labels"
    )
    args = parser.parse_args(argv[1:])

    random.seed(args.seed)
    with args.input as lines:
        for line in lines:
            line = line.strip()
            if not line:
                continue
            print(json.dumps(label_walk(json.loads(line))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
