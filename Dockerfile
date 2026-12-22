FROM ubuntu:24.04 AS base-tooling

ENV DEBIAN_FRONTEND=noninteractive

# Development tools and Python 3.12
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates curl gnupg git \
    openssh-client python3 python3-pip python3-venv \
    build-essential ripgrep less tmux vim unzip groff\
    && rm -rf /var/lib/apt/lists/*

# Preserve the Node.js 22 toolchain for existing targets.
FROM base-tooling AS tooling
# Node.js 22
RUN mkdir -p /etc/apt/keyrings \
    && curl -fsSL \
       https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" \
       > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Security testing derives from tooling, without cloud coding agents.
FROM tooling AS security-testing
RUN apt-get update && apt-get install -y --no-install-recommends \
    file binutils jq openssl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -s /bin/bash agent \
    && mkdir -p /sandbox/security-testing \
    && chown -R agent:agent /sandbox /home/agent
USER agent
ENV HOME=/sandbox/security-testing
WORKDIR /sandbox/security-testing

# Install the standalone coding agent in connected images only.
FROM tooling AS agent-tooling
RUN curl -fsSL https://omp.sh/install -o /tmp/install-omp.sh \
    && PI_INSTALL_DIR=/usr/local/bin sh /tmp/install-omp.sh --binary \
    && rm /tmp/install-omp.sh \
    && omp --version

# Standalone general-purpose image, without project-specific tooling or credentials.
FROM agent-tooling AS exploratory
ARG SANDBOX_WORKSPACE=/sandbox/workspace
RUN useradd -m -s /bin/bash agent \
    && mkdir -p "$SANDBOX_WORKSPACE/.local" "$SANDBOX_WORKSPACE/.config" "$SANDBOX_WORKSPACE/.omp" \
    && chown -R agent:agent /sandbox /home/agent \
    && chmod 700 "$SANDBOX_WORKSPACE/.omp"
USER agent
ENV HOME=${SANDBOX_WORKSPACE} \
    XDG_CONFIG_HOME=${SANDBOX_WORKSPACE}/.config \
    XDG_CACHE_HOME=${SANDBOX_WORKSPACE}/.cache \
    XDG_DATA_HOME=${SANDBOX_WORKSPACE}/.local/share \
    XDG_STATE_HOME=${SANDBOX_WORKSPACE}/.local/state \
    NPM_CONFIG_CACHE=${SANDBOX_WORKSPACE}/.npm
WORKDIR ${SANDBOX_WORKSPACE}

# Generic repository-backed projects opt into the credential helper.
FROM exploratory AS development
RUN git config --global 'credential.https://github.com.helper' \
    '!f() { if [ "$1" = get ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'

# Website-only pinned toolchain. These are independent build stages; the
# existing images never inherit Chromium, Node 24, gh or Gitleaks.
FROM node:24.24.0-bookworm-slim AS website-node

FROM golang:1.26.12-bookworm AS website-gitleaks
RUN set -eu; \
    CGO_ENABLED=0 GOBIN=/out go install github.com/zricethezav/gitleaks/v8@v8.30.1; \
    go version -m /out/gitleaks | grep -F 'h1:PmEvCfVI7ti9dV3s5aMZUY7sS2GxRvG3yzih7E+cS3w='

FROM base-tooling AS homelab-website
COPY --from=website-node /usr/local/bin/node /usr/local/bin/node
COPY --from=website-node /usr/local/include/node /usr/local/include/node
COPY --from=website-node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
COPY --from=website-gitleaks /out/gitleaks /usr/local/bin/gitleaks
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && test "$(node --version)" = v24.24.0 \
    && test "$(npm --version)" = 11.21.3 \
    && apt-get update \
    && apt-get install -y --no-install-recommends gh \
    && rm -rf /var/lib/apt/lists/*

# Install Chromium and the matching Ubuntu system dependencies as root at
# image build time. Keep the browser readable under the policy's /usr rule.
# Project JS packages still come from npm ci in the sandbox checkout.
ENV PLAYWRIGHT_BROWSERS_PATH=/usr/local/share/ms-playwright
RUN NPM_CONFIG_CACHE=/tmp/website-playwright-npm \
    npm exec --yes --package=playwright@1.65.2 -- \
      playwright install --with-deps --only-shell chromium \
    && chmod -R a+rX "$PLAYWRIGHT_BROWSERS_PATH" \
    && rm -rf /tmp/website-playwright-npm /var/lib/apt/lists/*

RUN curl -fsSL https://omp.sh/install -o /tmp/install-omp.sh \
    && PI_INSTALL_DIR=/usr/local/bin sh /tmp/install-omp.sh --binary \
    && rm /tmp/install-omp.sh \
    && omp --version

ARG SANDBOX_WORKSPACE=/sandbox/Homelab-Website
RUN useradd -m -s /bin/bash agent \
    && mkdir -p "$SANDBOX_WORKSPACE/.local" "$SANDBOX_WORKSPACE/.config" "$SANDBOX_WORKSPACE/.omp" \
    && chown -R agent:agent /sandbox /home/agent \
    && chmod 700 "$SANDBOX_WORKSPACE/.omp"
USER agent
ENV HOME=${SANDBOX_WORKSPACE} \
    XDG_CONFIG_HOME=${SANDBOX_WORKSPACE}/.config \
    XDG_CACHE_HOME=${SANDBOX_WORKSPACE}/.cache \
    XDG_DATA_HOME=${SANDBOX_WORKSPACE}/.local/share \
    XDG_STATE_HOME=${SANDBOX_WORKSPACE}/.local/state \
    NPM_CONFIG_CACHE=${SANDBOX_WORKSPACE}/.npm \
    ASTRO_TELEMETRY_DISABLED=1 \
    WRANGLER_SEND_METRICS=false \
    CLOUDFLARE_CF_FETCH_ENABLED=false
WORKDIR ${SANDBOX_WORKSPACE}
RUN git config --global 'credential.https://github.com.helper' \
    '!f() { if [ "$1" = get ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'

# Preserve the original default image and NetworkWatch-specific setup.
FROM agent-tooling AS networkwatch
# Create a non-root agent user
RUN useradd -m -s /bin/bash agent \
    && mkdir -p /sandbox/NetworkWatch/.local /sandbox/NetworkWatch/.config \
    && chown -R agent:agent /sandbox /home/agent

# Install AWS CLI v2
RUN set -eu; \
    case "$(uname -m)" in \
      x86_64) AWS_ARCH=x86_64 ;; \
      aarch64) AWS_ARCH=aarch64 ;; \
      *) echo "Unsupported architecture" >&2; exit 1 ;; \
    esac; \
    curl -fsSLo /tmp/awscliv2.zip \
      "https://awscli.amazonaws.com/awscli-exe-linux-${AWS_ARCH}.zip"; \
    unzip -q /tmp/awscliv2.zip -d /tmp/awscliv2; \
    /tmp/awscliv2/aws/install \
      --install-dir /usr/local/aws-cli \
      --bin-dir /usr/local/bin; \
    rm -rf /tmp/awscliv2 /tmp/awscliv2.zip

# Install PostgreSQL 18.7

# PostgreSQL binaries for disposable project integration tests
# Install binaries only; the agent initializes its own database at runtime.
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends postgresql-common; \
    sed -ri 's/^[# ]*create_main_cluster[ ]*=.*/create_main_cluster = false/' \
      /etc/postgresql-common/createcluster.conf; \
    install -d -m 0755 /usr/share/postgresql-common/pgdg; \
    curl -fsSL \
      https://www.postgresql.org/media/keys/ACCC4CF8.asc \
      -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc; \
    gpg --show-keys --with-colons \
      /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
      | grep -Fq 'B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8'; \
    printf '%s\n' \
      'Types: deb' \
      'URIs: https://apt.postgresql.org/pub/repos/apt' \
      'Suites: noble-pgdg' \
      'Components: main' \
      'Signed-By: /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc' \
      > /etc/apt/sources.list.d/pgdg.sources; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
      postgresql-18=18.7-1.pgdg24.04+2 \
      postgresql-client-18=18.7-1.pgdg24.04+2; \
    rm -rf /var/lib/apt/lists/*

# Make PostgreSQL administration commands available to the agent
ENV PATH="/usr/lib/postgresql/18/bin:${PATH}"

# Configure Git before switching users so a gateway-provided HOME does not
# hide the helper. The provider supplies the credential at request time.
RUN git config --system 'credential.https://github.com/Nick-NetwrkDef/NetworkWatch.git.helper' \
    '!f() { if [ "$1" = get ] && [ -n "${GITHUB_TOKEN:-}" ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'

USER agent

# Keep agent configuration separate from project files
ENV HOME=/home/agent \
    XDG_CONFIG_HOME=/home/agent/.config \
    XDG_CACHE_HOME=/home/agent/.cache \
    XDG_DATA_HOME=/home/agent/.local/share \
    NPM_CONFIG_CACHE=/home/agent/.npm

# Initialize the standalone agent’s persistent home directory
RUN mkdir -p /sandbox/NetworkWatch/.omp/agent \
    && chmod 700 /sandbox/NetworkWatch/.omp

ENV AWS_DEFAULT_REGION=us-east-2 AWS_EC2_METADATA_DISABLED=true

WORKDIR /sandbox/NetworkWatch
