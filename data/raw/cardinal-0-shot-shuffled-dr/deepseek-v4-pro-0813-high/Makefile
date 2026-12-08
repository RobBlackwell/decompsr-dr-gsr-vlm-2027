GOLEM   = ~/git/golem/golem.py
EXTRACT = ../../../../bin/extract-svgs.py

ANSWERS := answers.jsonl
IMAGES  := images

TEMP := $(shell date +%Y%m%d%H%M%S).jsonl

.PHONY: all clean

all: $(ANSWERS).xz $(IMAGES)

answers.jsonl.xz: answers.jsonl
	xz -k answers.jsonl

answers.jsonl: ../prompts.jsonl
	$(GOLEM) -v --provider openrouter --model "deepseek/deepseek-v4-pro-0813" --openrouter-provider "deepinfra/fp8" --reasoning_effort "high" --key "$$OPENROUTER_API_KEY" -f $< > $(TEMP)
	mv $(TEMP) $@

# The answers carry their diagrams as SVG source, so they are written
# back out as $(IMAGES)/<id>.svg -- the diagram answering question <id>.
# The directory is rebuilt from scratch so that diagrams left by an
# earlier, longer run are not mistaken for part of this one.
$(IMAGES): $(EXTRACT) $(ANSWERS)
	rm -rf $@
	$(EXTRACT) -v -o $@ $(ANSWERS)
	touch $@

clean:
	rm *.jsonl
	rm -rf $(IMAGES)
