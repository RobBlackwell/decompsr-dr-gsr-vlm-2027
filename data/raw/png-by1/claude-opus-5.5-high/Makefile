GOLEM = ~/git/golem/golem.py

TEMP := $(shell date +%Y%m%d%H%M%S).jsonl

answers.jsonl.xz: answers.jsonl
	xz -k answers.jsonl

answers.jsonl: ../prompts.jsonl
	$(GOLEM) -v --provider openrouter --model "anthropic/claude-opus-5.5" --openrouter-provider "anthropic" --reasoning_effort "high" --key "$$OPENROUTER_API_KEY" -f $< > $(TEMP)
	mv $(TEMP) $@

clean:
	rm *.jsonl
