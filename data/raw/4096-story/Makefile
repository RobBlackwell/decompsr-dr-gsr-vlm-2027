MAKE_STORIES := ../../../bin/make-stories.py
WALKS        := ../4096-labelled-walk/walks.jsonl
STYLE        := decompsr
OUT          := stories.jsonl

.PHONY: all clean

all: $(OUT)

$(OUT): $(MAKE_STORIES) $(WALKS)
	$(MAKE_STORIES) --style $(STYLE) $(WALKS) > $@

clean:
	rm -f $(OUT)
