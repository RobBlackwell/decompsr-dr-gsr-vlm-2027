GOLEM = ~/git/golem/golem.py

TEMP := $(shell date +%Y%m%d%H%M%S).jsonl

answers.jsonl.xz: answers.jsonl
	xz -k answers.jsonl

answers.jsonl: ../prompts.jsonl
	$(GOLEM) -v --provider openrouter --model "deepseek/deepseek-v4-pro-0813" --openrouter-provider "deepinfra/fp8" --reasoning_effort "high" --key "$$OPENROUTER_API_KEY" -f $< > $(TEMP)
	mv $(TEMP) $@

clean:
	rm *.jsonl
