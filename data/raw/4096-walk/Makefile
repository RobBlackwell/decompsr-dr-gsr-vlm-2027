WALKS := ../../../bin/walks.py
OUT   := walks.jsonl

.PHONY: all clean

all: $(OUT)

$(OUT): $(WALKS)
	$(WALKS) --seed 42 --length 4096 --walk 1 > $@

clean:
	rm -f $(OUT)
