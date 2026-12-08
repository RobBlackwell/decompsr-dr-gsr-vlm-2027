RENDER   := ../../../bin/render.py
KODE     := ../../../kodefinala
PYTHON   := $(KODE)/venv/bin/python
DRAW     := $(KODE)/draw_diagrams.py
CONVERT  := ../../../bin/walks-to-decompsr.py
WALKS    := ../labelled-walks/walks.jsonl
QUESTIONS := questions.jsonl
PROMPTS  := prompts.jsonl

# <n>.png is the diagram of the n-th walk in WALKS, drawn whole with the
# walk's own labels and every node the same colour (the NARANJA variant).
PNGS := $(addsuffix .png,$(shell seq $$(wc -l < $(WALKS))))

.PHONY: all clean

all: $(PNGS) $(QUESTIONS) $(PROMPTS)

# Each walk is drawn on its own in a scratch directory, from which only the
# rasterised SVG is kept.
%.png: $(WALKS) $(CONVERT) $(DRAW)
	rm -rf $*.tmp && mkdir $*.tmp
	sed -n '$*p' $(WALKS) | $(CONVERT) > $*.tmp/walk.jsonl
	$(PYTHON) $(DRAW) --jsonl $*.tmp/walk.jsonl --first-n 1 --original-only \
	    --version V2 --variant NARANJA --out-dir $*.tmp
	mv $*.tmp/*/diagram_original.png $@
	rm -rf $*.tmp

$(QUESTIONS): $(RENDER) $(QUESTIONS).jinja $(WALKS)
	$(RENDER) $(QUESTIONS).jinja > $@

# Each question's prompt carries its diagram, read in from <n>.png.
$(PROMPTS): $(RENDER) $(PROMPTS).jinja $(QUESTIONS) $(PNGS)
	$(RENDER) $(PROMPTS).jinja > $@

clean:
	rm -rf $(PNGS) $(QUESTIONS) $(PROMPTS) *.tmp
