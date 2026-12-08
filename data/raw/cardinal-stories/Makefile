MAKE_STORIES := ../../../bin/make-stories.py
WALKS        := ../labelled-walks/walks.jsonl
STYLE        := cardinal
OUT          := stories.jsonl

.PHONY: all clean

all: $(OUT)

$(OUT): $(MAKE_STORIES) $(WALKS)
	$(MAKE_STORIES) --style $(STYLE) $(WALKS) > $@

clean:
	rm -f $(OUT)
