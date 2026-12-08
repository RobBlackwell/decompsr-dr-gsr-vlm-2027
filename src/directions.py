"""Read the direction a model gave, the one way every script does.

Every score in the paper goes through read: 01-reb-analyse.py, and
03-reb-svg-by.py for the pieces, so that a
figure and a number in the text cannot disagree over what a model said.
"""

import json
import re

# The eight directions, anticlockwise from east, as cardinal terms.
COMPASS = ["east", "north-east", "north", "north-west",
           "west", "south-west", "south", "south-east"]

# The relative terms DecompSR asks for, each with its cardinal term.
RELATIVE = {
    "right": "east",
    "upper-right": "north-east",
    "above": "north",
    "upper-left": "north-west",
    "left": "west",
    "lower-left": "south-west",
    "below": "south",
    "lower-right": "south-east",
}

# Spellings a model uses for a direction, beyond the two vocabularies.
SYNONYMS = {
    "northeast": "north-east", "northwest": "north-west",
    "southeast": "south-east", "southwest": "south-west",
    "top-right": "north-east", "top-left": "north-west",
    "bottom-right": "south-east", "bottom-left": "south-west",
    "up": "north", "down": "south", "top": "north", "bottom": "south",
}

TERMS = set(COMPASS) | set(RELATIVE)

# A direction anywhere in a text, longest spellings first, so that
# "upper-right" is found whole rather than as "right". Spaces and
# underscores are allowed in place of the hyphen.
TERM = "|".join(
    sorted((t.replace("-", "[-_ ]?") for t in TERMS), key=len, reverse=True)
)


def canonical(term: str | None) -> str | None:
    """Return a direction as its cardinal term, or None if it names none."""
    if not term:
        return None
    t = re.sub(r"[\s_]+", "-", term.strip().strip("*`_\"'.:,;!").lower())
    t = SYNONYMS.get(t, t)
    if t in COMPASS:
        return t
    return RELATIVE.get(t)


# ---------------------------------------------------------------------------
# Reading an answer
# ---------------------------------------------------------------------------

# The line the DecompSR prompt marks an answer with; the last one counts.
MARKED = re.compile(r"#*\s*answer\s*:\s*(.*)", re.IGNORECASE)

# A field holding a direction in a JSON object, escaped or not, as the
# diagram-and-answer prompts ask for, or under a key of the model's own.
FIELD = re.compile(
    r'\\?"(?:answer|relation|direction)\\?"\s*:\s*\\?"(%s)\\?"' % TERM,
    re.IGNORECASE,
)

# A direction in braces, {"south-east"}, which some models write for a
# "JSON string".
BRACED = re.compile(r'\{\s*"(%s)"\s*\}' % TERM, re.IGNORECASE)

FENCED = re.compile(r"```[a-zA-Z]*\s*(.*?)\s*```", re.DOTALL)
BOLD = re.compile(r"\*\*([^*]+)\*\*")


def read(answer) -> str | None:
    """Return the direction an answer gives, as a cardinal term, or None.

    The ways of giving a direction are tried from the most to the least
    explicit, and the last instance of the first kind found is taken,
    since a model that hedges does so before settling: a marked
    '### Answer:' line; an answer, relation or direction field; a
    direction in braces; the answer as JSON, bare or fenced; the answer
    as a bare term; and in prose, a fence, a line or a bold phrase that is
    a direction and nothing else. A direction that is only mentioned in
    passing is not taken, so an answer that never commits is wrong.
    """
    if not isinstance(answer, str) or not answer.strip():
        return None
    text = answer.strip()

    marked = MARKED.findall(text)
    if marked:
        found = canonical(marked[-1]) or read_plain(marked[-1])
        if found:
            return found

    for pattern in (FIELD, BRACED):
        found = pattern.findall(text)
        if found:
            return canonical(found[-1])

    return read_plain(text)


def read_plain(text: str) -> str | None:
    """Return the direction a text gives as JSON or as a term set apart."""
    unfenced = FENCED.fullmatch(text.strip())
    body = unfenced.group(1) if unfenced else text.strip()
    try:
        value = json.loads(body)
    except json.JSONDecodeError:
        value = None
    if isinstance(value, str) and canonical(value):
        return canonical(value)
    if isinstance(value, dict):
        for item in value.values():
            if isinstance(item, str) and canonical(item):
                return canonical(item)

    if canonical(body):
        return canonical(body)

    lines = [line for line in body.splitlines() if line.strip()]
    for candidates in (FENCED.findall(text), lines, BOLD.findall(text)):
        terms = [canonical(c) for c in candidates if canonical(c)]
        if terms:
            return terms[-1]
    return None
