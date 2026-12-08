RENDER    := ../../../bin/render.py
QUESTIONS := questions.jsonl
PROMPTS   := prompts.jsonl
STORIES   := ../cardinal-stories/stories.jsonl
OUT       := $(QUESTIONS) $(PROMPTS)

.PHONY: all clean

all: $(OUT)

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(STORIES)
	$(RENDER) $(QUESTIONS).jinja > $@

$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -f $(OUT)
