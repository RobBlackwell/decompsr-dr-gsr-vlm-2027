# Sandbox images for asking Claude Code each question in ../prompts.jsonl on
# its own. The Makefile builds this from stdin, so there is no build context and
# nothing from the project can be copied into an image.
#
# Pinned on purpose: the base image tag and the Claude Code CLI version are the
# two things that would otherwise drift between runs. Bump CLAUDE_VERSION
# deliberately rather than tracking "latest". Kept the same as in
# ../claude-code-program, so that the two experiments run the same CLI.

# ---- proxy ------------------------------------------------------------------

# The sandbox has no route out. This is its only way to reach the network. It
# lets any host through, so that the web tools and the model's own scripts can
# reach the web, and logs every connection.
FROM debian:bookworm-slim AS proxy

RUN apt-get update && apt-get install -y --no-install-recommends tinyproxy-bin \
    && rm -rf /var/lib/apt/lists/*

RUN printf '%s\n' \
        'Port 8888' \
        'Timeout 600' \
        'LogLevel Connect' \
        'ConnectPort 443' \
        'ConnectPort 80' \
        > /etc/tinyproxy.conf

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

# An empty directory to work in; the Makefile mounts a fresh tmpfs over it and
# over the home directory, so no question sees what another left behind.
# Claude Code refuses to skip permissions as root.
RUN mkdir -p /sandbox/work && chown -R node:node /sandbox
WORKDIR /sandbox/work
USER node
CMD ["bash"]
