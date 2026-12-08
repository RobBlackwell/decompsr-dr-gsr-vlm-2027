#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["jinja2"]
# ///
"""Render a Jinja template.

The template names the data it wants, so a data set is described in one
place -- the template -- rather than split between a template and the
command line that fills it. Three functions are given to the template for
that: jsonl(path), the objects read from a JSONL file, text(path), the
contents of a file as a string, and base64(path), the contents of a file
base64-encoded, which is how a binary file such as an image is put in a
data URL. All take paths relative to the template's own directory, so a
template can be rendered from anywhere.

The objects jsonl() returns are addressed by attribute, story.start.label
rather than story["start"]["label"], so that they read the same way in a
Jinja expression as they do in a Python format string: a template can
pass them straight to str.format, and "{start.label}" will find them.

The json filter writes a value as JSON, which is what makes a JSONL
template possible: a record per line, each rendered by one filter. The
shuffle filter puts a sequence in a random but repeatable order.
"""

import argparse
import base64
import hashlib
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, StrictUndefined


def namespaced(value):
    """Return the value with its objects addressable by attribute."""
    if isinstance(value, dict):
        return SimpleNamespace(**{k: namespaced(v) for k, v in value.items()})
    if isinstance(value, list):
        return [namespaced(item) for item in value]
    return value


def read_jsonl(base: Path, path: str) -> list:
    """Return the objects read from a JSONL file, one per non-blank line."""
    with (base / path).open() as lines:
        return [namespaced(json.loads(line)) for line in lines if line.strip()]


def read_text(base: Path, path: str) -> str:
    """Return the contents of a file as a string."""
    return (base / path).read_text()


def read_base64(base: Path, path: str) -> str:
    """Return the contents of a file, base64-encoded, as a string."""
    return base64.b64encode((base / path).read_bytes()).decode("ascii")


def shuffle(value, seed) -> list:
    """Return the items in a random order, fixed by the given seed.

    The generator is seeded with the seed and the items themselves, so
    that one seed still orders each sequence differently: were the seed
    the whole of it, every sequence of a given length would be reordered
    the same way. The seed is named by the template, and the same seed
    over the same items always gives the same order.
    """
    items = list(value)
    key = json.dumps([seed, items], sort_keys=True, default=str)
    random.Random(hashlib.sha256(key.encode()).digest()).shuffle(items)
    return items


def render(template: Path) -> str:
    """Return the rendered template, with its data read relative to it."""
    base = template.parent
    environment = Environment(
        undefined=StrictUndefined, keep_trailing_newline=True
    )
    environment.filters["json"] = json.dumps
    environment.filters["shuffle"] = shuffle
    environment.globals.update(
        jsonl=lambda path: read_jsonl(base, path),
        text=lambda path: read_text(base, path),
        base64=lambda path: read_base64(base, path),
    )
    return environment.from_string(template.read_text()).render()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog=argv[0], description="Render a Jinja template."
    )
    parser.add_argument("template", type=Path, help="the template to render")
    args = parser.parse_args(argv[1:])

    sys.stdout.write(render(args.template))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
