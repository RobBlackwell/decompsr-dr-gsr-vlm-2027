# Sandbox images for having Claude Code write a program to solve the problems
# in ../prompts.jsonl. The Makefile builds this from stdin, so there is no build
# context and nothing from the project can be copied into an image.
#
# Pinned on purpose: the base image tag and the Claude Code CLI version are the
# two things that would otherwise drift between runs. Bump CLAUDE_VERSION
# deliberately rather than tracking "latest".

# ---- proxy ------------------------------------------------------------------

# The sandbox has no route out. This is its only way to reach the network, and
# it lets through the Claude API and nothing else.
FROM debian:bookworm-slim AS proxy

RUN apt-get update && apt-get install -y --no-install-recommends tinyproxy-bin \
    && rm -rf /var/lib/apt/lists/*

RUN printf '%s\n' \
        'Port 8888' \
        'Timeout 600' \
        'LogLevel Connect' \
        'ConnectPort 443' \
        'Filter "/etc/tinyproxy/allowed"' \
        'FilterDefaultDeny Yes' \
        'FilterExtended Yes' \
        > /etc/tinyproxy.conf \
    && mkdir -p /etc/tinyproxy \
    && echo '^api\.anthropic\.com$' > /etc/tinyproxy/allowed

USER nobody
CMD ["tinyproxy", "-d", "-c", "/etc/tinyproxy.conf"]

# ---- sandbox ----------------------------------------------------------------

FROM node:22-bookworm-slim AS sandbox

ARG CLAUDE_VERSION=2.1.311

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        jq \
        git \
        ripgrep \
        python3 \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @anthropic-ai/claude-code@${CLAUDE_VERSION}

ENV CLAUDE_VERSION=${CLAUDE_VERSION}
ENV DISABLE_AUTOUPDATER=1
ENV CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1

# Mirrors the host's layout, so the solver's ../prompts.jsonl is the same path
# inside as out. Claude Code refuses to skip permissions as root.
RUN mkdir -p /sandbox/solver && chown -R node:node /sandbox
WORKDIR /sandbox/solver
USER node
CMD ["bash"]
