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

# <n>-<i>.png is the diagram of the i-th run of eight steps of the n-th walk
# in WALKS, drawn on its own with the walk's own labels and every node the
# same colour (the NARANJA variant): the nine points the eight steps join,
# and the lines between them. A walk of length k has k/8 of them. Walks of
# length 8 or less are skipped, as they would have at most one diagram, of
# the whole walk, and those longer than 64 are left out.
# The steps are counted in the order the story in STORIES tells them once
# its clauses are shuffled by SEED, which is the order
# decompsr-0-shot-shuffled tells the story in, so the steps of a diagram
# need not be neighbours in the walk, nor their lines meet.
PNGS := $(shell jq -rn 'foreach inputs as $$w (0; . + 1; \
            . as $$n | select($$w.length > 8 and $$w.length <= 64) \
            | range(1; $$w.length / 8 + 1) | "\($$n)-\(.).png")' $(WALKS))

.PHONY: all clean

all: $(PNGS) $(QUESTIONS) $(PROMPTS)

# the stem is <n>-<i>: the n-th story, shuffled, cut down to its i-th run of
# eight steps, and with it to the points the steps join. It is drawn on its
# own in a scratch directory, from which only the rasterised SVG is kept.
%.png: $(STORIES) $(CONVERT) $(DRAW)
	n=$$(echo $* | cut -d- -f1); i=$$(echo $* | cut -d- -f2); \
	rm -rf $*.tmp && mkdir $*.tmp && \
	sed -n "$${n}p" $(STORIES) \
	    | $(CONVERT) --seed $(SEED) --size 8 --run $$i > $*.tmp/walk.jsonl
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
