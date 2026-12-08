LABEL_WALKS := ../../../bin/label-walks.py
WALKS       := ../4096-walk/walks.jsonl
SEED        := 1
OUT         := walks.jsonl

.PHONY: all clean

all: $(OUT)

$(OUT): $(LABEL_WALKS) $(WALKS)
	$(LABEL_WALKS) --seed $(SEED) $(WALKS) > $@

clean:
	rm -f $(OUT)
