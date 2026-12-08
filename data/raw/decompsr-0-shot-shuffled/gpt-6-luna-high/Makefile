GOLEM = ~/git/golem/golem.py

TEMP := $(shell date +%Y%m%d%H%M%S).jsonl

answers.jsonl.xz: answers.jsonl
	xz -k answers.jsonl

answers.jsonl: ../prompts.jsonl
	$(GOLEM) -v --provider openrouter --model "openai/gpt-6-luna" --openrouter-provider "openai" --reasoning_effort "high" --key "$$OPENROUTER_API_KEY" -f $< > $(TEMP)
	mv $(TEMP) $@

clean:
	rm *.jsonl
