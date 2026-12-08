WALKS := ../../../bin/walks.py
OUT   := walks.jsonl

.PHONY: all clean

all: $(OUT)

$(OUT): $(WALKS)
	$(WALKS) --seed 42 --length "2,4,8,16,32,64,128,256,512,1024,2048" --walk 1:11 > $@

clean:
	rm -f $(OUT)
