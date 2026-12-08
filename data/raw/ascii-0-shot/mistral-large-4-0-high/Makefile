GOLEM = ~/git/golem/golem.py

TEMP := $(shell date +%Y%m%d%H%M%S).jsonl

answers.jsonl.xz: answers.jsonl
	xz -k answers.jsonl

answers.jsonl: ../prompts.jsonl
	$(GOLEM) -v --provider openrouter --model "mistralai/mistral-large-4-0" --openrouter-provider "mistral" --reasoning_effort "high" --key "$$OPENROUTER_API_KEY" -f $< > $(TEMP)
	mv $(TEMP) $@

clean:
	rm *.jsonl
