# claude-code-opus-5.5-high --- ask Claude Code each question in ../prompts.jsonl
# on its own, as the sibling directories ask the models through golem, so that
# the difference is the agent harness and its tools. The question is the whole
# of the prompt: no extra instructions, unlike ../claude-code-program.
#
# Each question gets a fresh container, so the experiment cannot see the rest of
# the project: not questions.jsonl, not prompts.jsonl, not the other answers,
# and not the other questions. It starts in an empty directory on a tmpfs, with
# a tmpfs home and a read-only filesystem otherwise, and keeps its usual tools,
# Bash and the web ones among them. Its only way out is a proxy, one per
# question, that lets through any host and logs every connection. Nothing of the
# host's ~/.claude comes along.
#
# The questions bill the subscription, by the login in $(CREDS), which is shared
# with the other sandboxed runs and kept away from this one: the store itself is
# never mounted in the sandbox, which gets only a short-lived access token read
# from it, renewed on the host when it is near expiry. CLAUDE_CODE_OAUTH_TOKEN,
# from `claude setup-token`, takes precedence if set. ANTHROPIC_API_KEY is
# deliberately not passed to the sandbox.
#
#   make login      # one-off interactive OAuth login, when the store has none
#   make -j4        # ask every question, and produce answers.jsonl and
#                   # answers.jsonl.xz
#   make runs/7.json  # just question 7
#   make score      # marks by hops against ../questions.jsonl, on the host
#   make clean      # back to Makefile and Dockerfile, after a failure too: the
#                   # runs and answers go, and any proxy left running. The
#                   # images stay in Docker's cache.
#
# The questions are resumable: each is its own target. A session that runs out
# of time has answered wrongly, so that is recorded and not retried; a session
# that ends in an error (a rate limit, say) or a failure of Docker fails the
# target, and the next make asks again.
#
# Outputs:
#   runs/<id>.prompt       the question as given to Claude Code
#   runs/<id>.trace.jsonl  full stream-json transcript of the session
#   runs/<id>.proxy.log    every connection the session tried, allowed or refused
#   runs/<id>.json         the answer record for that question
#   answers.jsonl          the answer records, one per line in prompt order, in
#                          the shape golem writes: id, provider, model,
#                          timestamp, request, response, answer, repeat
#   run-info.txt           what was run, with what versions --- keep with the data

# ---- knobs ------------------------------------------------------------------

MODEL  ?= claude-opus-5-5
EFFORT ?= high
# Per-question time limit in seconds, for the whole session.
TIMEOUT ?= 900

PROMPTS   := ../prompts.jsonl
QUESTIONS := ../questions.jsonl
RUNS      := runs
ANSWERS   := answers.jsonl
RUNINFO   := run-info.txt

IDS     := $(shell jq -r .id $(PROMPTS))
RECORDS := $(IDS:%=$(RUNS)/%.json)

IMAGE       := decompsr-claude-code-qa
PROXY_IMAGE := $(IMAGE)-proxy
PROXY       := $(IMAGE)-proxy
NETWORK     := $(IMAGE)-net
STAMP       := .image.stamp

# Credential store for sandboxed runs, kept outside the repo.
CREDS       ?= $(HOME)/.claude-docker
CREDS_FILE  := $(CREDS)/.claude/.credentials.json
CREDS_RUN   := docker run --rm --user "$(shell id -u):$(shell id -g)" \
	-e HOME=/home/claude -v "$(CREDS):/home/claude" -w /tmp
# Held while the login is renewed, so that parallel questions renew it once.
LOCK        := .token.lock
# Renew the access token when it has less than this many seconds left.
TOKEN_MARGIN := 1800

# ---- the agent --------------------------------------------------------------

# --dangerously-skip-permissions: nobody is there to answer a prompt, and the
# container is the security boundary. WebFetch and WebSearch are allowed.
CLAUDE_ARGS := \
	--model $(MODEL) \
	--effort $(EFFORT) \
	--output-format stream-json \
	--verbose \
	--dangerously-skip-permissions \
	--disable-slash-commands \
	--no-session-persistence

# The node user's home and working directory are fresh tmpfs mounts; everything
# else is read-only.
LOCKDOWN := --rm --cap-drop ALL --security-opt no-new-privileges \
	--pids-limit 512 --memory 4g --memory-swap 4g --read-only \
	--tmpfs /tmp --tmpfs /home/node:uid=1000,gid=1000 \
	--tmpfs /sandbox/work:uid=1000,gid=1000

.PHONY: all image login score clean $(RUNINFO)

# Never leave a partial file behind when a recipe fails, and keep the
# per-question intermediates, which are part of the data.
.DELETE_ON_ERROR:
.SECONDARY:

all: $(ANSWERS).xz

image: $(STAMP)

# Built from stdin, so that no build context is sent.
$(STAMP): Dockerfile
	docker build --target proxy -t $(PROXY_IMAGE) - < $<
	docker build --target sandbox -t $(IMAGE) - < $<
	docker image inspect --format '{{.Id}}' $(IMAGE) > $@

# One-off: log in inside the image. The tokens land in $(CREDS) on the host.
login: | $(STAMP)
	@mkdir -p "$(CREDS)"
	@echo "Type /login at the Claude prompt, then /exit once you are signed in."
	$(CREDS_RUN) -it $(IMAGE) claude

# ---- credentials ------------------------------------------------------------

# A one-line request outside the sandbox, with no tools, because the CLI renews
# an expired login only when it needs it and the proxy would refuse the renewal.
# Only when the token is near expiry, and under a lock, because a renewal
# replaces the refresh token and two at once would race. A stale lock, from a
# make that was killed, goes with `make clean`.
FETCH_TOKEN = if [ -z "$$CLAUDE_CODE_OAUTH_TOKEN" ]; then \
	  test -f "$(CREDS_FILE)" \
	    || { echo "No credentials: run 'make login' first." >&2; exit 1; }; \
	  until mkdir $(LOCK) 2>/dev/null; do sleep 1; done; \
	  jq -e --argjson now "$$(date +%s)" \
	      '.claudeAiOauth.expiresAt / 1000 > $$now + $(TOKEN_MARGIN)' \
	      "$(CREDS_FILE)" >/dev/null \
	    || $(CREDS_RUN) $(IMAGE) claude -p --model $(MODEL) --effort low \
	         --tools "" --no-session-persistence "Reply with the word ok." \
	         >/dev/null \
	    || { rmdir $(LOCK); \
	         echo "Could not use the login in $(CREDS): try 'make login'." >&2; \
	         exit 1; }; \
	  rmdir $(LOCK); \
	  CLAUDE_CODE_OAUTH_TOKEN=$$(jq -r .claudeAiOauth.accessToken "$(CREDS_FILE)") \
	    && export CLAUDE_CODE_OAUTH_TOKEN; \
	fi;

# ---- questions --------------------------------------------------------------

# The prompts are single-turn chats; the one user message is the question.
$(RUNS)/%.prompt: $(PROMPTS)
	@mkdir -p $(RUNS)
	jq -e -j --argjson id $* \
	  'select(.id == $$id) | .messages | select(length == 1) | .[0].content' \
	  $< > $@

# One question, one fresh container and its own proxy, so that questions can run
# in parallel. The internal network has no route out; the proxy alone sits on
# both it and bridge. -e with no value passes a credential without it reaching
# the command line. Exit code 124 is the time limit; anything else that is not
# a clean result is a failure of the run, not an answer.
$(RUNS)/%.json: $(RUNS)/%.prompt | $(STAMP)
	@net=$(NETWORK)-$*; proxy=$(PROXY)-$*; trace=$(RUNS)/$*.trace.jsonl; \
	trap 'docker logs $$proxy > $(RUNS)/$*.proxy.log 2>&1; \
	      docker rm -f $$proxy >/dev/null 2>&1; \
	      docker network rm $$net >/dev/null 2>&1' EXIT; \
	$(FETCH_TOKEN) \
	docker rm -f $$proxy >/dev/null 2>&1; \
	docker network rm $$net >/dev/null 2>&1; \
	docker network create --internal $$net >/dev/null && \
	docker run -d --name $$proxy --cap-drop ALL \
	  --security-opt no-new-privileges $(PROXY_IMAGE) >/dev/null && \
	docker network connect $$net $$proxy || exit 1; \
	timestamp=$$(date -u +%Y-%m-%dT%H:%M:%S+00:00); rc=0; \
	docker run -i $(LOCKDOWN) --network $$net \
	  -e CLAUDE_CODE_OAUTH_TOKEN \
	  -e HTTPS_PROXY=http://$$proxy:8888 -e https_proxy=http://$$proxy:8888 \
	  -e HTTP_PROXY=http://$$proxy:8888 -e http_proxy=http://$$proxy:8888 \
	  $(IMAGE) timeout $(TIMEOUT) claude -p $(CLAUDE_ARGS) \
	  < $< > $$trace.tmp 2> $@.err || rc=$$?; \
	if [ $$rc -eq 124 ]; then \
	  echo "Question $*: timed out after $(TIMEOUT)s, recorded as unanswered" >&2; \
	elif [ $$rc -ne 0 ] || ! jq -e -s \
	    'map(select(.type=="result")) | last | .is_error == false' \
	    $$trace.tmp >/dev/null 2>&1; then \
	  echo "Question $*: session failed (exit $$rc), see $$trace.failed" >&2; \
	  cat $@.err >&2; \
	  mv $$trace.tmp $$trace.failed; rm -f $@.err; exit 1; \
	fi; \
	mv $$trace.tmp $$trace; \
	jq -n -c \
	  --argjson id $* \
	  --argjson rc $$rc \
	  --arg timestamp "$$timestamp" \
	  --arg model "$(MODEL)" --arg effort "$(EFFORT)" \
	  --arg args "$(strip $(CLAUDE_ARGS))" \
	  --rawfile prompt $< --rawfile err $@.err --slurpfile trace $$trace \
	  '($$trace | map(select(.type=="result")) | last) as $$result \
	   | { id: $$id, \
	       provider: "claude-code", \
	       model: $$model, \
	       timestamp: $$timestamp, \
	       request: { prompt: $$prompt, model: $$model, effort: $$effort, \
	                  args: $$args }, \
	       response: ($$result // {}) + { exit_code: $$rc, stderr: $$err }, \
	       answer: (($$result.result // "") | gsub("^\\s+|\\s+$$"; "")), \
	       repeat: 0 }' > $@; \
	rc=$$?; rm -f $@.err; exit $$rc

$(ANSWERS): $(RECORDS)
	cat $^ > $@.tmp
	mv $@.tmp $@
	$(MAKE) --no-print-directory $(RUNINFO)

$(ANSWERS).xz: $(ANSWERS)
	xz -k -f $<

$(RUNINFO):
	@{ \
	    echo "date:           $$(date -u +%Y-%m-%dT%H:%M:%SZ)"; \
	    echo "model:          $(MODEL)"; \
	    echo "effort:         $(EFFORT)"; \
	    echo "cli version:    $$(docker run --rm $(IMAGE) claude --version)"; \
	    echo "image:          $$(cat $(STAMP))"; \
	    echo "prompts sha256: $$(shasum -a 256 $(PROMPTS) | cut -d' ' -f1)"; \
	    echo "timeout:        $(TIMEOUT)"; \
	    echo "timed out:      $$(jq -s 'map(select(.response.exit_code == 124)) | length' $(ANSWERS))"; \
	    echo "cost usd:       $$(jq -s 'map(.response.total_cost_usd // 0) | add' $(ANSWERS))"; \
	    echo "args:           $(strip $(CLAUDE_ARGS))"; \
	  } > $@

# ---- results ----------------------------------------------------------------

# On the host: the sandbox never sees ../questions.jsonl. For a quick look;
# src/01-reb-analyse.py is the record.
score: $(ANSWERS)
	@jq -n -r --slurpfile q $(QUESTIONS) --slurpfile a $< \
	  '($$a | INDEX(.id)) as $$answers \
	   | [ $$q[] | . + { right: ((($$answers[.id | tostring].answer // "") \
	                              | (fromjson? // .)) == .answer) } ] \
	   | (group_by(.length)[] \
	      | "\(.[0].length)\t\(map(select(.right)) | length)/\(length)"), \
	     "all\t\(map(select(.right)) | length)/\(length)"'

# ---- housekeeping -----------------------------------------------------------

# || true for when there is nothing to remove, or Docker is not running.
clean:
	@docker ps -aq --filter name='^$(PROXY)-' | xargs docker rm -f >/dev/null 2>&1 || true
	@docker network ls -q --filter name='^$(NETWORK)-' | xargs docker network rm >/dev/null 2>&1 || true
	rm -rf $(RUNS) $(ANSWERS) $(ANSWERS).tmp $(ANSWERS).xz $(RUNINFO) $(STAMP)
	rmdir $(LOCK) 2>/dev/null || true
