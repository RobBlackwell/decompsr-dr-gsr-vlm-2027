# Diagrammatic Reasoning with DecompSR

This repository contains the code and data to accompany:

> Blackwell, R.E., McPheat, L., Elezgarai Miguel, J., Azkune, G. and
> Cohn, A.G., 2027. Decomposed Spatial Reasoning with Diagrams.
> [GSR-VLM 2027](https://gsr-vlm.org): Workshop on Geometric & Spatial
> Reasoning in Vision-Language Models at AAAI 2027.

We extend
DecompSR, a procedurally generated multi-hop spatial reasoning benchmark,
with PNG, SVG and ASCII-art diagrams of the same walks, and test
contemporary AI models on chains of up to 2048 reasoning hops.

Each question describes a king's random walk on a grid -- a chain of k
hops between labelled squares -- and asks for the direction of the walk's
end from its start, one of the eight compass directions. Every model is
asked 0-shot, for k = 2, 4, 8, ... 2048, with ten walks for each k: 110
questions in all, the same 110 in every experiment.

## Layout

- `data/raw/` -- the walks, the stories told of them, and one folder per
  experiment, holding each model's answers.
- `bin/` -- tools that generate the walks, stories, diagrams and prompts.
- `src/` -- scripts that score the answers and draw the figures.
- `etc/templates.toml` -- the sentence templates the stories are told with.
- `reports/figures/` -- the figures and tables the scripts in `src/` write.
- `kodefinala/` -- DecompSR diagram code, used to draw the
  PNG diagrams.

## Data pipeline

Everything derives from one set of walks, so that every experiment asks
about the same walks with the same question ids:

```
data/raw/walks/walks.jsonl                 bin/walks.py (seed 42)
  -> data/raw/labelled-walks/walks.jsonl   bin/label-walks.py
       -> decompsr-stories/, cardinal-stories/   bin/make-stories.py
       -> each experiment's diagrams, questions.jsonl and prompts.jsonl
```

Stories are shuffled with seed `20260907`, and the diagrams are drawn in
the same order, so that every modality tells a walk the same way.

## Experiments

Each folder under `data/raw/` is one experiment:

| Folder | What the model is shown |
| --- | --- |
| `decompsr-0-shot-shuffled` | DecompSR-style text stories |
| `cardinal-0-shot-shuffled` | stories in precise cardinal directions |
| `cardinal-0-shot-shuffled-dr` | the same, asking the model to draw an SVG of the walk before answering |
| `png-0-shot`, `svg-0-shot`, `ascii-0-shot` | the whole walk as one diagram |
| `png-by{1,2,4,8}`, `svg-by{1,2,4,8}` | the walk cut into pieces of m steps, one diagram per piece, for k <= 64 |

Each experiment folder has a `Makefile` that builds its diagrams,
`questions.jsonl` (with the correct answers) and `prompts.jsonl` from the
`.jinja` templates beside it. Each model has a subfolder whose `Makefile`
sends the prompts to that model and keeps its replies, compressed, as
`answers.jsonl.xz`.

The models are Claude Opus 5.5, DeepSeek V4 Pro, Gemini 3.1 Pro, Gemini
3.8 Flash, GPT-6 Luna, Grok 4.7, Mistral Large 4, Qwen 3.7 Plus and `fm`,
Apple's on-device foundation model. DeepSeek V4 Pro was not run on the PNG
experiments, since no provider served it with image input. The
`claude-code-*` folders are agentic runs of Claude Code, kept for
reference but left out of every figure.

The `4096-*` folders are a one-off check that the story generator and a
simple solver stay consistent on a walk of 4096 hops; they are not part of
the paper's results.

## Reproducing the figures

The analysis needs Python 3.12 or later and [uv](https://docs.astral.sh/uv/).
The model answers are committed, so the figures can be redrawn without
calling any model.

First rebuild each experiment's `questions.jsonl` and decompress the
answers beside their `.xz` files:

```sh
for d in data/raw/*-0-shot* data/raw/*-by[1248]; do
    make -C "$d" questions.jsonl
done
find data/raw -name answers.jsonl.xz -exec xz -dk {} \;
```

Decompress the answers with `xz` as above rather than through a model
folder's `make`, which would query the model again.

Then run the scripts from `src/`; each writes to `reports/figures/`:

```sh
cd src
uv run 01-reb-analyse.py
```

| Script | Output |
| --- | --- |
| `01-reb-analyse.py` | per-experiment heatmaps, `score-heatmap-comparison.pdf`, `score-heatmap-overall.pdf` |
| `03-reb-svg-by.py` | scores and per-k bar charts for the pieces experiments |
| `06-reb-example.py` | `fig-example.pdf`, one walk as a DecompSR story, a PNG and an ASCII diagram, side by side |
| `07-reb-by-heatmap.py` | `score-heatmap-by.pdf` |
| `08-reb-answer-directions.py` | `answer-directions.pdf`, how often each direction is the correct answer, by k |
| `09-reb-token-violins.py` | output tokens of right and wrong answers, `token-violins-*.pdf` and `token-medians*.tex` |
| `10-reb-costs.py` | cost by model and experiment, `costs.tex` |
| `11-reb-cost-accuracy.py` | `cost-accuracy.pdf`, accuracy against cost |
| `12-reb-cone-heatmap.py` | `score-heatmap-overall-cone.pdf`, scores that also accept a 45-degree cone reading of each direction |
| `13-reb-svg-validity.py` | how many of the drawings in `cardinal-0-shot-shuffled-dr` are valid SVG |

`directions.py` holds the one parser every script uses to read a model's
answer.

### Scoring

- Each question gets one answer, the first repeat.
- A question left unanswered counts as wrong, and its cell is hatched.
- The correct answer is strict: a point is north of another only if it is
  straight above it, and anything off the axes is one of the diagonals.
  `12-reb-cone-heatmap.py` shows the scores under the looser cone reading.

## Re-running the models

The model folders' Makefiles call
[golem](https://github.com/RobBlackwell/golem), a separate tool for
sending prompts to model providers that is not included here, at
`~/git/golem/golem.py`. API keys are read from environment variables such
as `OPENROUTER_API_KEY`. `10-reb-costs.py` also uses golem's `costs.py` to
price the runs. The PNG experiments draw their diagrams with
`kodefinala/draw_diagrams.py`, run from a virtual environment at
`kodefinala/venv`, which can be created with:

```sh
python3 -m venv kodefinala/venv
kodefinala/venv/bin/pip install -r kodefinala/requirements.txt
```

## Licence

This repository is released under the GNU General Public License, version
3; see `LICENSE`. The exception is `kodefinala/`, whose code is under the
MIT licence in `kodefinala/LICENSE.txt`, and whose copy of the DecompSR
dataset (`DecompSR-78E2.zip`) is released under CC0.
