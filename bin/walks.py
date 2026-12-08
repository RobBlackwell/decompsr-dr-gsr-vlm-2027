#!/usr/bin/env python3
"""A self-avoiding king's random walk of length N is a sequence of N+1
distinct points on the infinite integer lattice Z^2 starting at (0, 0),
where each step moves to one of the eight neighbouring squares:
(dx, dy) in {-1, 0, 1}^2 \\ {(0, 0)}.
"""

import argparse
import json
import random
import sys
from collections.abc import Iterator

Point = tuple[int, int]

ORIGIN: Point = (0, 0)

# Legal moves for a King in chess
KING_MOVES: list[Point] = [
    (0, 1),  # North
    (1, 1),  # Northeast
    (1, 0),  # East
    (1, -1),  # Southeast
    (0, -1),  # South
    (-1, -1),  # Southwest
    (-1, 0),  # West
    (-1, 1),  # Northwest
]


def has_room(point: Point, needed: int, visited: set[Point], radius: int) -> bool:
    """Return whether at least needed unvisited points, other than point
    itself, are reachable from point by King's moves through unvisited points.

    Reaching a point outside the square of the given radius around the origin,
    which bounds every visited point, means the region is unbounded.
    """
    seen: set[Point] = {point}
    frontier: list[Point] = [point]
    while frontier:
        x, y = frontier.pop()
        for dx, dy in KING_MOVES:
            neighbour = (x + dx, y + dy)
            if neighbour in seen or neighbour in visited:
                continue
            if abs(neighbour[0]) > radius or abs(neighbour[1]) > radius:
                return True
            seen.add(neighbour)
            if len(seen) > needed:
                return True
            frontier.append(neighbour)
    return False


def random_walk(length: int, start: Point = ORIGIN) -> list[Point]:
    """Generate a self-avoiding King's walk of length steps.

    Return an ordered list of points from start.
    """
    path: list[Point] = [start]
    visited: set[Point] = {start}
    if length <= 0:
        return path

    # Bounds every visited point; it never shrinks on backtracking, which is
    # harmless because has_room only needs an upper bound.
    radius = max(abs(start[0]), abs(start[1]))

    def candidates(point: Point) -> Iterator[Point]:
        """Yield the neighbours of point in a random order."""
        x, y = point
        moves = KING_MOVES[:]  # copy
        random.shuffle(moves)
        return ((x + dx, y + dy) for dx, dy in moves)

    # Depth first search with an explicit stack rather than recursion, so the
    # walk length is not limited by Python's recursion limit. Each entry holds
    # the untried neighbours of the corresponding point in path.
    stack: list[Iterator[Point]] = [candidates(start)]
    while stack:
        for neighbour in stack[-1]:
            if neighbour in visited:
                continue

            # Skip moves into a pocket too small for the remaining steps:
            # they can never complete the walk, and searching them exhaustively
            # takes exponential time.
            needed = length - len(path)
            if not has_room(neighbour, needed, visited, radius):
                continue

            # Make the move
            visited.add(neighbour)
            path.append(neighbour)
            if len(path) == length + 1:
                return path
            radius = max(radius, abs(neighbour[0]), abs(neighbour[1]))
            stack.append(candidates(neighbour))
            break
        else:
            # Dead end: backtrack
            stack.pop()
            if stack:
                visited.discard(path.pop())

    return path


def print_walk(points: list[Point], walk: int) -> None:
    """Print the walk as a single JSON line: an object with a length (number
    of steps), the walk number, start and end points, and a points attribute
    listing points with x and y attributes."""
    start_x, start_y = points[0]
    end_x, end_y = points[-1]
    print(
        json.dumps(
            {
                "length": len(points) - 1,
                "walk": walk,
                "start": {"x": start_x, "y": start_y},
                "end": {"x": end_x, "y": end_y},
                "points": [{"x": x, "y": y} for x, y in points],
            }
        )
    )


def int_range(text: str) -> range:
    """Parse a single term of a command line argument into a range of integers.

    A plain integer N means the single value N; slice syntax START:STOP[:STEP]
    means range(START, STOP, STEP), so the STOP value is excluded.
    """
    parts = text.split(":")
    if len(parts) > 3:
        raise argparse.ArgumentTypeError(f"invalid range {text!r}: too many colons")

    try:
        values = [int(part) for part in parts]
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid range {text!r}: expected N or START:STOP[:STEP]"
        ) from None

    if len(values) == 1:
        return range(values[0], values[0] + 1)
    if len(values) == 3 and values[2] == 0:
        raise argparse.ArgumentTypeError(f"invalid range {text!r}: step must not be 0")
    return range(*values)


def int_list(text: str) -> list[int]:
    """Parse a command line argument into a list of integers.

    The argument is a comma separated list of terms, each of which is either a
    plain integer N or slice syntax START:STOP[:STEP] (STOP excluded), so
    "1:101,200,300" means the values 1 to 100 followed by 200 and 300. Values
    are listed in the order given, including any repeats.
    """
    terms = [term.strip() for term in text.split(",")]
    if any(not term for term in terms):
        raise argparse.ArgumentTypeError(f"invalid list {text!r}: empty term")

    return [value for term in terms for value in int_range(term)]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0], description="Generate a self-avoiding King's random walk."
    )
    parser.add_argument(
        "--length",
        type=int_list,
        required=True,
        help="number of steps in the walk, as a comma separated list of "
        "integers and/or ranges START:STOP[:STEP] (STOP excluded), "
        "printing one walk per length",
    )
    parser.add_argument(
        "--walk",
        type=int_list,
        default=[1],
        help="walk number, as a comma separated list of integers and/or "
        "ranges START:STOP[:STEP] (STOP excluded), printing one walk per "
        "walk number (default: 1)",
    )
    parser.add_argument(
        "--seed", type=int, default=None, help="random seed for reproducible walks"
    )
    args = parser.parse_args(argv[1:])

    random.seed(args.seed)
    for length in args.length:
        for walk in args.walk:
            print_walk(random_walk(length), walk)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
