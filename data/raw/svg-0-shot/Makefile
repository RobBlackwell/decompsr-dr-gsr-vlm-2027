RENDER   := ../../../bin/render.py
DRAW     := ../../../bin/walk-to-svg.py
WALKS    := ../labelled-walks/walks.jsonl
STORIES  := ../decompsr-stories/stories.jsonl
# the seed decompsr-0-shot-shuffled shuffles its stories with
SEED     := 20260907
QUESTIONS := questions.jsonl
PROMPTS  := prompts.jsonl

# <n>.svg is the diagram of the n-th walk in WALKS, drawn whole with the
# walk's own labels: a filled circle per point and a line per step. It is
# drawn from the n-th story in STORIES, the same walk told, so that its
# lines and points come in the order the story's clauses are shuffled into
# by SEED, the order decompsr-0-shot-shuffled tells the story in.
SVGS := $(addsuffix .svg,$(shell seq $$(wc -l < $(WALKS))))

.PHONY: all clean

all: $(SVGS) $(QUESTIONS) $(PROMPTS)

%.svg: $(STORIES) $(DRAW)
	sed -n '$*p' $(STORIES) | $(DRAW) --seed $(SEED) > $@

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(WALKS)
	$(RENDER) $(QUESTIONS).jinja > $@

# Each question's prompt carries its diagram, read in from <n>.svg.
$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS) $(SVGS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -rf $(SVGS) $(QUESTIONS) $(PROMPTS)
