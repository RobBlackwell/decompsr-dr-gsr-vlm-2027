# claude-code --- have Claude Code write a program that solves ../prompts.jsonl,
# then run that program on each question, as a comparison with the models asked
# to answer the questions themselves in the sibling directories.
#
# There are two stages, both in Docker, so the experiment cannot see the rest of
# the project: not questions.jsonl, not the other models' answers.
#
#   generate  `claude -p` gets prompt.txt, the directory solver/ to write in and
#             ../prompts.jsonl read-only. Its only way out is a proxy that lets
#             through api.anthropic.com. Web tools are off, and nothing of the
#             host's ~/.claude comes along.
#   solve     solve.py runs once per question with the question on stdin. It
#             gets no network, no credentials, no prompts.jsonl, a read-only
#             filesystem and no file but itself.
#
# Only solver/ is mounted, not this directory, so the sandbox can neither edit
# this Makefile, which runs on the host, nor read the answers of an earlier run.
#
# Generation bills the subscription, by the login in $(CREDS), which is shared
# with the other sandboxed runs and kept away from this one: the store itself is
# never mounted in the sandbox, which gets only a short-lived access token read
# from it. CLAUDE_CODE_OAUTH_TOKEN, from `claude setup-token`, takes precedence
# if set. ANTHROPIC_API_KEY is deliberately not passed to the sandbox.
#
#   make login      # one-off interactive OAuth login, when the store has none
#   make -j4        # generate solve.py, run it on every question, and produce
#                   # answers.jsonl and answers.jsonl.xz
#   make generate   # just the program
#   make score      # marks by hops against ../questions.jsonl, on the host
#   make clean-runs # drop the per-question runs and the answers, keep the program
#   make clean      # back to prompt.txt, Makefile and Dockerfile, after a failure
#                   # too: the program and answers.jsonl.xz go, and any proxy left
#                   # running. The images stay in Docker's cache.
#
# The questions are resumable: each is its own target. A program that crashes or
# times out on a question has answered it wrongly, so that is recorded and not
# retried; only a failure of Docker itself fails the target. Changing prompt.txt
# generates a new program, which costs money, and reruns every question.
#
# Outputs:
#   solver/solve.py   the program, and anything else Claude left beside it
#   trace.jsonl       full stream-json transcript of the session
#   proxy.log         every connection the session tried, allowed or refused
#   runs/<id>.prompt  the question as given to the program
#   runs/<id>.json    the answer record for that question
#   answers.jsonl     the answer records, one per line in prompt order, in the
#                     shape golem writes: id, provider, model, timestamp,
#                     request, response, answer, repeat
#   run-info.txt      what was run, with what versions --- keep with the data

# ---- knobs ------------------------------------------------------------------

MODEL  ?= claude-opus-5-5
EFFORT ?= high
# Per-question time limit in seconds. prompt.txt tells Claude this figure.
TIMEOUT ?= 60

PROMPTS   := ../prompts.jsonl
QUESTIONS := ../questions.jsonl
SOLVER    := solver/solve.py
TRACE     := trace.jsonl
RUNS      := runs
ANSWERS   := answers.jsonl
RUNINFO   := run-info.txt

IDS     := $(shell jq -r .id $(PROMPTS))
RECORDS := $(IDS:%=$(RUNS)/%.json)

IMAGE       := decompsr-claude-code
PROXY_IMAGE := $(IMAGE)-proxy
PROXY       := $(IMAGE)-proxy
NETWORK     := $(IMAGE)-net
STAMP       := .image.stamp

# Credential store for sandboxed runs, kept outside the repo.
CREDS       ?= $(HOME)/.claude-docker
CREDS_FILE  := $(CREDS)/.claude/.credentials.json
CREDS_RUN   := docker run --rm --user "$(shell id -u):$(shell id -g)" \
	-e HOME=/home/claude -v "$(CREDS):/home/claude" -w /tmp

# ---- the agent --------------------------------------------------------------

# --dangerously-skip-permissions: nobody is there to answer a prompt, and the
# container is the security boundary. The web tools would go nowhere through
# the proxy; denying them means the model does not spend turns finding that out.
CLAUDE_ARGS := \
	--model $(MODEL) \
	--effort $(EFFORT) \
	--output-format stream-json \
	--verbose \
	--dangerously-skip-permissions \
	--disallowedTools WebFetch,WebSearch \
	--disable-slash-commands \
	--no-session-persistence

LOCKDOWN := --rm --cap-drop ALL --security-opt no-new-privileges \
	--pids-limit 512 --memory 4g

.PHONY: all generate image login score clean clean-runs $(RUNINFO)

# Never leave a partial file behind when a recipe fails, and keep the
# per-question intermediates, which are part of the data.
.DELETE_ON_ERROR:
.SECONDARY:

all: $(ANSWERS).xz

generate: $(SOLVER)

image: $(STAMP)

# Built from stdin, so that no build context is sent.
$(STAMP): Dockerfile
	docker build --target proxy -t $(PROXY_IMAGE) - < $<
	docker build --target sandbox -t $(IMAGE) - < $<
	docker image inspect --format '{{.Id}}' $(IMAGE) > $@

# ---- generate ---------------------------------------------------------------

# A one-line request outside the sandbox, with no tools, because the CLI renews
# an expired login only when it needs it and the proxy would refuse the renewal.
# It also shows that the login can use $(MODEL) before anything else is spent.
FETCH_TOKEN = if [ -z "$$CLAUDE_CODE_OAUTH_TOKEN" ]; then \
	  $(CREDS_RUN) $(IMAGE) claude -p --model $(MODEL) --effort low --tools "" \
	    --no-session-persistence "Reply with the word ok." >/dev/null \
	    || { echo "Could not use the login in $(CREDS): try 'make login'." >&2; exit 1; }; \
	  CLAUDE_CODE_OAUTH_TOKEN=$$(jq -r .claudeAiOauth.accessToken "$(CREDS_FILE)") \
	    && export CLAUDE_CODE_OAUTH_TOKEN; \
	fi;

# The image is order-only: rebuilding it should not buy a new program. solver/
# starts empty, so that a new session cannot read what the last one wrote. The
# internal network has no route out; the proxy alone sits on both it and bridge.
# -e with no value passes a credential without it reaching the command line.
$(SOLVER): prompt.txt $(PROMPTS) | $(STAMP)
	@test -n "$$CLAUDE_CODE_OAUTH_TOKEN" || test -f "$(CREDS_FILE)" \
	  || { echo "No credentials: run 'make login' first." >&2; exit 1; }
	rm -rf solver && mkdir solver
	date -u +%Y-%m-%dT%H:%M:%S+00:00 > $(TRACE).time
	@trap 'docker logs $(PROXY) > proxy.log 2>&1; \
	       docker rm -f $(PROXY) >/dev/null 2>&1; \
	       docker network rm $(NETWORK) >/dev/null 2>&1' EXIT; \
	$(FETCH_TOKEN) \
	docker rm -f $(PROXY) >/dev/null 2>&1; \
	docker network rm $(NETWORK) >/dev/null 2>&1; \
	docker network create --internal $(NETWORK) >/dev/null && \
	docker run -d --name $(PROXY) --cap-drop ALL \
	  --security-opt no-new-privileges $(PROXY_IMAGE) >/dev/null && \
	docker network connect $(NETWORK) $(PROXY) && \
	docker run -i $(LOCKDOWN) --network $(NETWORK) \
	  -e CLAUDE_CODE_OAUTH_TOKEN \
	  -e HTTPS_PROXY=http://$(PROXY):8888 -e https_proxy=http://$(PROXY):8888 \
	  -e HTTP_PROXY=http://$(PROXY):8888 -e http_proxy=http://$(PROXY):8888 \
	  -v "$(CURDIR)/solver:/sandbox/solver" \
	  -v "$(abspath $(PROMPTS)):/sandbox/prompts.jsonl:ro" \
	  $(IMAGE) claude -p $(CLAUDE_ARGS) < prompt.txt > $(TRACE).tmp \
	  || { echo "Generation failed, see $(TRACE).failed" >&2; \
	       mv $(TRACE).tmp $(TRACE).failed; exit 1; }
	mv $(TRACE).tmp $(TRACE)
	@jq -e -s 'map(select(.type=="result")) | last | .is_error == false' \
	    $(TRACE) >/dev/null \
	  || { echo "Session did not succeed, see $(TRACE)" >&2; mv $(TRACE) $(TRACE).failed; exit 1; }
	test -f $(SOLVER)
	touch $(SOLVER)

# One-off: log in inside the image. The tokens land in $(CREDS) on the host.
login: | $(STAMP)
	@mkdir -p "$(CREDS)"
	@echo "Type /login at the Claude prompt, then /exit once you are signed in."
	$(CREDS_RUN) -it $(IMAGE) claude

# ---- solve ------------------------------------------------------------------

# The prompts are single-turn chats; the one user message is the question.
$(RUNS)/%.prompt: $(PROMPTS)
	@mkdir -p $(RUNS)
	jq -e -j --argjson id $* \
	  'select(.id == $$id) | .messages | select(length == 1) | .[0].content' \
	  $< > $@

# One question, one fresh container, with solve.py alone mounted, so that it
# cannot fall back on anything else Claude wrote. Exit codes 125 to 127 mean the
# container never ran the program; any other failure is the program's own.
$(RUNS)/%.json: $(RUNS)/%.prompt $(SOLVER) | $(STAMP)
	@timestamp=$$(date -u +%Y-%m-%dT%H:%M:%S+00:00); rc=0; \
	docker run -i $(LOCKDOWN) --network none --read-only --memory-swap 4g \
	  -v "$(CURDIR)/$(SOLVER):/sandbox/solver/solve.py:ro" \
	  $(IMAGE) timeout $(TIMEOUT) python3 solve.py \
	  < $< > $@.out 2> $@.err || rc=$$?; \
	case $$rc in 125|126|127) \
	  echo "Question $*: docker exited $$rc: $$(cat $@.err)" >&2; \
	  rm -f $@.out $@.err; exit 1;; \
	esac; \
	jq -n -c \
	  --argjson id $* \
	  --argjson rc $$rc \
	  --arg timestamp "$$timestamp" \
	  --arg model "$(MODEL)" --arg effort "$(EFFORT)" \
	  --arg solver "$$(shasum -a 256 $(SOLVER) | cut -d' ' -f1)" \
	  --rawfile prompt $< --rawfile out $@.out --rawfile err $@.err \
	  '{ id: $$id, \
	     provider: "claude-code", \
	     model: $$model, \
	     timestamp: $$timestamp, \
	     request: { prompt: $$prompt, model: $$model, effort: $$effort, \
	                solver_sha256: $$solver }, \
	     response: { exit_code: $$rc, stdout: $$out, stderr: $$err }, \
	     answer: ($$out | gsub("^\\s+|\\s+$$"; "")), \
	     repeat: 0 }' > $@; \
	rc=$$?; rm -f $@.out $@.err; exit $$rc

$(ANSWERS): $(RECORDS)
	cat $^ > $@.tmp
	mv $@.tmp $@
	$(MAKE) --no-print-directory $(RUNINFO)

$(ANSWERS).xz: $(ANSWERS)
	xz -k -f $<

$(RUNINFO):
	@{ \
	    echo "date:           $$(date -u +%Y-%m-%dT%H:%M:%SZ)"; \
	    echo "generated:      $$(cat $(TRACE).time 2>/dev/null)"; \
	    echo "model:          $(MODEL)"; \
	    echo "effort:         $(EFFORT)"; \
	    echo "cli version:    $$(docker run --rm $(IMAGE) claude --version)"; \
	    echo "image:          $$(cat $(STAMP))"; \
	    echo "prompt sha256:  $$(shasum -a 256 prompt.txt | cut -d' ' -f1)"; \
	    echo "prompts sha256: $$(shasum -a 256 $(PROMPTS) | cut -d' ' -f1)"; \
	    echo "solver sha256:  $$(shasum -a 256 $(SOLVER) | cut -d' ' -f1)"; \
	    echo "solver lines:   $$(wc -l < $(SOLVER))"; \
	    echo "timeout:        $(TIMEOUT)"; \
	    echo "args:           $(strip $(CLAUDE_ARGS))"; \
	  } > $@

# ---- results ----------------------------------------------------------------

# On the host, and only after the program has been fixed: the sandbox never
# sees ../questions.jsonl. For a quick look; src/01-reb-analyse.py is the record.
score: $(ANSWERS)
	@jq -n -r --slurpfile q $(QUESTIONS) --slurpfile a $< \
	  '($$a | INDEX(.id)) as $$answers \
	   | [ $$q[] | . + { right: ((($$answers[.id | tostring].answer // "") \
	                              | (fromjson? // .)) == .answer) } ] \
	   | (group_by(.length)[] \
	      | "\(.[0].length)\t\(map(select(.right)) | length)/\(length)"), \
	     "all\t\(map(select(.right)) | length)/\(length)"'

# ---- housekeeping -----------------------------------------------------------

clean-runs:
	rm -rf $(RUNS) $(ANSWERS) $(ANSWERS).tmp $(RUNINFO)

# || true for when there is nothing to remove, or Docker is not running.
clean: clean-runs
	@docker rm -f $(PROXY) >/dev/null 2>&1 || true
	@docker network rm $(NETWORK) >/dev/null 2>&1 || true
	rm -rf solver $(TRACE) $(TRACE).tmp $(TRACE).time $(TRACE).failed \
	  proxy.log $(ANSWERS).xz $(STAMP)
