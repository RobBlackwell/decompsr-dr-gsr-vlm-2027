import json
import re
import sys


def main():
    text = sys.stdin.read()
    parts = text.split("```")
    diagram = parts[1] if len(parts) >= 3 else text
    question = parts[2] if len(parts) >= 3 else text

    m = re.search(r"label\s+(\S+?)\s+from\s+the\s+label\s+(\S+?)\s*\?", question)
    if not m:
        m = re.search(r"label\s+(\S+?)\s+from\s+the\s+label\s+(\S+?)\s*\?", text)
    target, ref = m.group(1), m.group(2)

    pos = {}
    for r, line in enumerate(diagram.split("\n")):
        for lm in re.finditer(r"[A-Za-z0-9_]+", line):
            # centre column of the label
            pos.setdefault(lm.group(), (r, (lm.start() + lm.end() - 1) / 2.0))

    tr, tc = pos[target]
    rr, rc = pos[ref]
    vert = "upper" if tr < rr else "lower" if tr > rr else ""
    horiz = "left" if tc < rc else "right" if tc > rc else ""
    if vert and horiz:
        rel = vert + "-" + horiz
    elif vert:
        rel = "above" if vert == "upper" else "below"
    else:
        rel = horiz
    print(json.dumps({"relation": rel}))


main()
