RENDER   := ../../../bin/render.py
KODE     := ../../../kodefinala
PYTHON   := $(KODE)/venv/bin/python
DRAW     := $(KODE)/draw_diagrams.py
CONVERT  := ../../../bin/walks-to-decompsr.py
WALKS    := ../labelled-walks/walks.jsonl
QUESTIONS := questions.jsonl
PROMPTS  := prompts.jsonl

# <n>.txt is the ASCII diagram of the n-th walk in WALKS, drawn whole with
# the walk's own labels and every node the same colour (the NARANJA variant).
TXTS := $(addsuffix .txt,$(shell seq $$(wc -l < $(WALKS))))

.PHONY: all clean

all: $(TXTS) $(QUESTIONS) $(PROMPTS)

# Each walk is drawn on its own in a scratch directory, from which only the
# ASCII image is kept.
%.txt: $(WALKS) $(CONVERT) $(DRAW)
	rm -rf $*.tmp && mkdir $*.tmp
	sed -n '$*p' $(WALKS) | $(CONVERT) > $*.tmp/walk.jsonl
	$(PYTHON) $(DRAW) --jsonl $*.tmp/walk.jsonl --first-n 1 --original-only \
	    --version V2 --variant NARANJA --no-raster --out-dir $*.tmp
	mv $*.tmp/*/diagram_original.txt $@
	rm -rf $*.tmp

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(WALKS)
	$(RENDER) $(QUESTIONS).jinja > $@

# Each question's prompt carries its diagram, read in from <n>.txt.
$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS) $(TXTS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -rf $(TXTS) $(QUESTIONS) $(PROMPTS) *.tmp
