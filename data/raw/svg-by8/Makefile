RENDER   := ../../../bin/render.py
DRAW     := ../../../bin/walk-to-svg.py
WALKS    := ../labelled-walks/walks.jsonl
STORIES  := ../decompsr-stories/stories.jsonl
# the seed decompsr-0-shot-shuffled shuffles its stories with
SEED     := 20260907
QUESTIONS := questions.jsonl
PROMPTS  := prompts.jsonl

# <n>-<i>.svg is the diagram of the i-th run of eight steps of the n-th
# story in STORIES, drawn on its own with the story's own labels: the
# points the eight steps join, and the lines between them. A walk of length
# k has k/8 of them. The steps are counted in the order the story tells
# them once its clauses are shuffled by SEED, which is the order
# decompsr-0-shot-shuffled tells the story in, so the eight steps of a
# diagram need not be neighbours in the walk, nor their lines meet. Walks
# of length 8 or less are skipped, as they would have at most one diagram,
# of the whole walk, and those longer than 64 are left out.
SVGS := $(shell jq -rn 'foreach inputs as $$w (0; . + 1; \
            . as $$n | select($$w.length > 8 and $$w.length <= 64) \
            | range(1; $$w.length / 8 + 1) | "\($$n)-\(.).svg")' $(WALKS))

.PHONY: all clean

all: $(SVGS) $(QUESTIONS) $(PROMPTS)

# the stem is <n>-<i>: the n-th story, shuffled, cut down to its i-th run of eight steps
%.svg: $(STORIES) $(DRAW)
	n=$$(echo $* | cut -d- -f1); i=$$(echo $* | cut -d- -f2); \
	sed -n "$${n}p" $(STORIES) \
	    | $(DRAW) --seed $(SEED) --size 8 --run $$i > $@

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(WALKS)
	$(RENDER) $(QUESTIONS).jinja > $@

# Each question's prompt carries its diagrams, read in from <n>-<i>.svg.
$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS) $(SVGS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -rf *.svg $(QUESTIONS) $(PROMPTS)
