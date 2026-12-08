"""Check that solve.py answers the 4096-hop story in stories.jsonl correctly.

The story is put into a prompt the way the decompsr-0-shot-shuffled
experiment asks its questions: the clauses shuffled with the seed
20260907, followed by the question of where the walk's end lies from its
start. The prompt is written to prompt.txt and fed to solve.py on standard
input, exactly as a model would be asked, and its answer is compared with
the answer the story was told with.

Since a right answer could be luck, every clause of the story is also
parsed on its own with solve.py's parser and compared with the true offset
between its two points, and the labels are checked to be unique, so that
the walk the solver rebuilds can only be the walk that was told.

Run from this directory with `python3 check.py`; it prints a report and
exits non-zero if anything is wrong.
"""

import importlib.util
import json
import random
import subprocess
import sys

SEED = 20260907

PREAMBLE = """\
Given a story about spatial relations among objects, answer the relation between two queried objects. Possible relations are: above, below, left, right, upper-left, upper-right, lower-left, and lower-right. If a sentence in the story is describing clock-wise information, then 12 denotes above, 1 and 2 denote upper-right, 3 denotes right, 4 and 5 denote lower-right, 6 denotes below, 7 and 8 denote lower-left, 9 denote left, 10 and 11 denote upper-left. If the sentence is describing cardinal directions, then north denotes above, east denotes right, south denotes below, and west denotes left.

Your answer should be a JSON string only, one of "above", "below", "left", "right", "upper-left", "upper-right", "lower-left", or "lower-right".
"""


def load_solve():
    """Load solve.py as a module, to reach its sentence parser."""
    spec = importlib.util.spec_from_file_location("solve", "solve.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    with open("stories.jsonl") as f:
        story = json.loads(f.readline())
    solve = load_solve()
    failures = 0

    # Ask solve.py the question as a separate process, as a model is asked.
    clauses = list(story["story"])
    random.Random(SEED).shuffle(clauses)
    prompt = (PREAMBLE + "\n" + "\n".join(clauses) + "\n\n"
              f"In which direction is the label {story['end']['label']} "
              f"from the label {story['start']['label']}?")
    with open("prompt.txt", "w") as f:
        f.write(prompt)
    result = subprocess.run([sys.executable, "solve.py"], input=prompt,
                            capture_output=True, text=True, check=True)
    answer = json.loads(result.stdout)
    correct = answer == story["answer"]
    failures += not correct
    print(f"Story: walk {story['walk']}, {story['length']} hops, "
          f"from {story['start']['label']} {story['start']['x'], story['start']['y']} "
          f"to {story['end']['label']} {story['end']['x'], story['end']['y']}")
    print(f"solve.py answers {json.dumps(answer)}; "
          f"the correct answer is {json.dumps(story['answer'])}: "
          f"{'CORRECT' if correct else 'WRONG'}")

    # Check the labels are unique, so that each names one point.
    labels = [p["label"] for p in story["points"]]
    unique = len(set(labels)) == len(labels)
    failures += not unique
    print(f"{len(labels)} points, {len(set(labels))} distinct labels")

    # Check each clause against the true offset between its two points.
    where = {p["label"]: (p["x"], p["y"]) for p in story["points"]}
    unparsed = wrong = 0
    for clause in story["story"]:
        parsed = solve.parse(clause)
        if parsed is None:
            unparsed += 1
            print(f"  unparsed: {clause}")
            continue
        x, y, offset = parsed
        true = (where[x][0] - where[y][0], where[x][1] - where[y][1])
        if offset != true:
            wrong += 1
            print(f"  wrong: {clause} parsed as {offset}, truly {true}")
    failures += unparsed + wrong
    print(f"{len(story['story'])} clauses: {unparsed} unparsed, "
          f"{wrong} parsed wrongly")

    print("PASS" if failures == 0 else "FAIL")
    sys.exit(failures != 0)


if __name__ == "__main__":
    main()
