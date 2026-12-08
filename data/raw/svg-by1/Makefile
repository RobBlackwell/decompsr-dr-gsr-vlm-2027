RENDER   := ../../../bin/render.py
DRAW     := ../../../bin/walk-to-svg.py
WALKS    := ../labelled-walks/walks.jsonl
STORIES  := ../decompsr-stories/stories.jsonl
# the seed decompsr-0-shot-shuffled shuffles its stories with
SEED     := 20260907
QUESTIONS := questions.jsonl
PROMPTS  := prompts.jsonl
# the longest walk asked about; the questions template has the same limit
MAXLEN   := 64

# <n>-<i>.svg is the diagram of the i-th step of the n-th story in STORIES,
# drawn on its own with the story's own labels: the two points the step
# joins, and the line between them. A walk of length k has k of them. The
# steps are counted in the order the story tells them once its clauses are
# shuffled by SEED, which is the order decompsr-0-shot-shuffled tells the
# story in. Walks longer than MAXLEN are skipped, but still counted, so
# that n numbers the walks the same way here as everywhere else.
SVGS := $(shell jq -rn --argjson max $(MAXLEN) \
            'foreach inputs as $$w (0; . + 1; \
            . as $$n | select($$w.length <= $$max) \
            | range(1; $$w.length + 1) | "\($$n)-\(.).svg")' $(WALKS))

.PHONY: all clean

all: $(SVGS) $(QUESTIONS) $(PROMPTS)

# the stem is <n>-<i>: the n-th story, shuffled, cut down to its i-th step
%.svg: $(STORIES) $(DRAW)
	n=$$(echo $* | cut -d- -f1); i=$$(echo $* | cut -d- -f2); \
	sed -n "$${n}p" $(STORIES) \
	    | $(DRAW) --seed $(SEED) --size 1 --run $$i > $@

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(WALKS)
	$(RENDER) $(QUESTIONS).jinja > $@

# Each question's prompt carries its diagrams, read in from <n>-<i>.svg.
$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS) $(SVGS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -rf *.svg $(QUESTIONS) $(PROMPTS)
