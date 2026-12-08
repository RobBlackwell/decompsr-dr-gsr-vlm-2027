RENDER   := ../../../bin/render.py
KODE     := ../../../kodefinala
PYTHON   := $(KODE)/venv/bin/python
DRAW     := $(KODE)/draw_diagrams.py
CONVERT  := ../../../bin/walks-to-decompsr.py
WALKS    := ../labelled-walks/walks.jsonl
STORIES  := ../decompsr-stories/stories.jsonl
# the seed decompsr-0-shot-shuffled shuffles its stories with
SEED     := 20260907
QUESTIONS := questions.jsonl
PROMPTS  := prompts.jsonl
# the longest walk asked about; the questions template has the same limit
MAXLEN   := 64

# <n>-<i>.png is the diagram of the i-th step of the n-th walk in WALKS,
# drawn on its own with the walk's own labels: the two points the step
# joins, and the line between them. A walk of length k has k of them. Walks
# longer than MAXLEN are skipped, but still counted, so that n numbers the
# walks the same way here as everywhere else.
# The steps are counted in the order the story in STORIES tells them once
# its clauses are shuffled by SEED, which is the order
# decompsr-0-shot-shuffled tells the story in.
PNGS := $(shell jq -rn --argjson max $(MAXLEN) \
            'foreach inputs as $$w (0; . + 1; \
            . as $$n | select($$w.length <= $$max) \
            | range(1; $$w.length + 1) | "\($$n)-\(.).png")' $(WALKS))

.PHONY: all clean

all: $(PNGS) $(QUESTIONS) $(PROMPTS)

# the stem is <n>-<i>: the n-th story, shuffled, cut down to its i-th step,
# and with it to the points the step joins. It is drawn on its own in a
# scratch directory, from which only the rasterised SVG is kept.
%.png: $(STORIES) $(CONVERT) $(DRAW)
	n=$$(echo $* | cut -d- -f1); i=$$(echo $* | cut -d- -f2); \
	rm -rf $*.tmp && mkdir $*.tmp && \
	sed -n "$${n}p" $(STORIES) \
	    | $(CONVERT) --seed $(SEED) --size 1 --run $$i > $*.tmp/walk.jsonl
	$(PYTHON) $(DRAW) --jsonl $*.tmp/walk.jsonl --first-n 1 --original-only \
	    --version V2 --variant NARANJA --out-dir $*.tmp
	mv $*.tmp/*/diagram_original.png $@
	rm -rf $*.tmp

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(WALKS)
	$(RENDER) $(QUESTIONS).jinja > $@

# Each question's prompt carries its diagrams, read in from <n>-<i>.png.
$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS) $(PNGS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -rf *.png *.tmp $(QUESTIONS) $(PROMPTS)
