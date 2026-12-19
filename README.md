# OpenShell AI coding sandboxes

Create profile-driven AI coding sandboxes on a Linux workstation with NVIDIA OpenShell and Docker.

| Profile | Tools and access |
| --- | --- |
| NetworkWatch (default) | OMP, PostgreSQL 18.7, AWS CLI, persistent agent data and scoped GitHub provider |
| Exploratory | OMP and general development tools; no project credentials, persistent volumes or GitHub rules |
| Homelab website | OMP, Node.js 24, Chromium, Gitleaks, scoped GitHub provider and persistent OMP data |
| Security testing | Local tools only; no external workload egress, credentials or persistent volumes |

## Files and responsibilities

| File | Purpose |
| --- | --- |
| [create-sandbox.sh](create-sandbox.sh) / [scripts/sandbox.py](scripts/sandbox.py) | Host entry point and profile validation/creation engine |
| [profiles/](profiles/) | Sandbox names, images, resources, workspaces, providers, policies and volumes |
| [policies/networkwatch.yaml](policies/networkwatch.yaml) | Scoped GitHub, npm, Python, AI and documentation endpoints |
| [policies/exploratory.yaml](policies/exploratory.yaml) | Connected policy without GitHub access |
| [policies/homelab-website.yaml](policies/homelab-website.yaml) | Website-only GitHub scope, npm audits, Sigstore and AI endpoints |
| [policies/security-testing.yaml](policies/security-testing.yaml) | Empty network allowlist, restricted filesystem and hard-requirement Landlock |
| [Dockerfile](Dockerfile) | Ubuntu 24.04 tooling; exploratory, development, homelab-website, security-testing and default NetworkWatch targets |
| [npm_registry_policy.txt](npm_registry_policy.txt) | Historical npm access commands for the selected sandbox |

### Security boundaries

The agent may edit source, use approved providers, build, test and administer a disposable sandbox-local database containing synthetic data. Keep Docker, the Docker socket, host sudo access, host databases, staging/production credentials, signing secrets and real client data outside the sandbox. Keep secrets and real client data out of the repository, too.

Dockerfile changes require a rebuild and new sandbox. Policy changes can be applied to running sandboxes through the CLI; repository edits alone do not deploy either.

## Create a sandbox

Run on the Linux host running the OpenShell gateway and Docker daemon, as your normal user. For a first checkout:

~~~bash
git clone https://github.com/Nick-NetwrkDef/OpenShell_Config.git
cd OpenShell_Config
~~~

For an existing checkout, run `git pull --ff-only`. If needed, correct the remote with `git remote set-url origin https://github.com/Nick-NetwrkDef/OpenShell_Config.git`.

Host dependency (Python 3.9+ with PyYAML, Ubuntu/Debian):

~~~bash
sudo apt-get install python3-yaml
~~~

List profiles and preview commands without contacting Docker or OpenShell:

~~~bash
./create-sandbox.sh --list-profiles
./create-sandbox.sh --profile networkwatch --number 10 --dry-run
./create-sandbox.sh --profile exploratory --name python-lab --dry-run
~~~

NetworkWatch (interactive):

~~~bash
./create-sandbox.sh
~~~

Enter the sandbox number (e.g. 9), or pass `--profile networkwatch --number 9`. Setup runs steps 1 through 4 and prints the sandbox name and entry commands for step 5.

Exploratory:

~~~bash
./create-sandbox.sh --profile exploratory --name python-lab
# Optional resource overrides:
./create-sandbox.sh --profile exploratory --name ai-lab --cpu 4 --memory 8Gi
~~~

Exploratory uses `/sandbox/workspace` and can run alongside NetworkWatch without its volumes. Export important files before deletion. See [creating profiles](docs/creating-profiles.md) for custom projects.

## Homelab website

~~~bash
./create-sandbox.sh --profile homelab-website --name dev --dry-run
./create-sandbox.sh --profile homelab-website --name dev
~~~

Requires the dedicated `homelab-website-github-rw` provider, restricted to
the website repository. Node.js 24.24.0, npm 11.21.3, Chromium for
Playwright 1.65.2, and Gitleaks 8.30.1 are installed in this image only.
The project installs its JavaScript dependencies with `npm ci`; no database
or Cloudflare credentials are required. See the [website runbook](docs/homelab-website.md)
for provider scope, tests and loopback preview forwarding.

## Offline security testing

~~~bash
./create-sandbox.sh --profile security-testing --name local-lab --dry-run
./create-sandbox.sh --profile security-testing --name local-lab
~~~

For authorized or synthetic local tests. Includes Python, Node.js, Git, compiler tools, OpenSSL, jq, file and binutils. No OMP, cloud APIs, providers, host mounts, named volumes, GitHub or package registry access. Only the workspace, temporary directory and null device are writable; Landlock must enforce filesystem policy.

The host build downloads packages; isolation applies to the running workload, not the build or gateway management channel. Local processes can communicate. Global policies, later policy changes and approvals can override isolation. Inspect global policy before creation; never attach providers or approve network requests. Setup checks the effective policy and withholds entry commands if verification fails.

Follow [offline validation](docs/security-testing.md) before loading untrusted inputs. For a physical air gap or hostile malware analysis, use disposable isolated infrastructure with independent network enforcement.

The numbered guide below covers NetworkWatch. Exploratory and security testing skip provider attachment, Git clone, named volumes and PostgreSQL setup. The website uses its own provider and OMP volume, not PostgreSQL.

## 1. Host prerequisites

- Docker Engine, running OpenShell gateway/CLI, Git and Python with PyYAML.
- SSH/SFTP and SSHFS for optional VS Code access (step 7).
- NetworkWatch GitHub provider in the active workspace, matching the `provider` in [profiles/networkwatch.yaml](profiles/networkwatch.yaml).

With `--driver-config-json`, the gateway must admit the driver configuration and named volumes. Some versions require explicit operator authorization/labels; do not bypass admission.

~~~bash
docker version
openshell --version
openshell status
openshell sandbox list
openshell provider list
~~~

Review the Dockerfile and selected policy before building. OpenShell_Config is public and can be cloned over HTTPS without credentials; the project checkout in step 5 uses the attached provider.

## 2. Build a new sandbox image (host)

Setup builds the selected Dockerfile target and uses a temporary container to verify the non-root agent, OMP, Node.js, Python, Git and PostgreSQL for NetworkWatch. Use the same image tag and commands for manual builds. [Profile settings](profiles/networkwatch.yaml) · [Creation engine](scripts/sandbox.py)

Rebuild/recreate to pick up package changes. Upstream packages and installers can change between builds; record the image digest for reproducibility. The gateway must resolve the image tag; remote gateways need an authorized registry.

## 3. Create a coding sandbox (host)

NetworkWatch runs detached with 3 CPUs, 6 GiB RAM, image `openshell-networkwatch:dev` and name prefix `openshell-networkwatch`. Its base policy is `policies/networkwatch.yaml`.

Two named Docker volumes retain XDG data (`networkwatch-kilo-data`, legacy name) and OMP sessions (`networkwatch-omp-data`). Setup neither mounts nor deletes the old Kilo configuration volume, and does not rename/delete existing sandboxes, images or volumes. Only one sandbox may use the writable volumes at a time. Setup exits and names the container if a volume is in use. Save work and stop its owner before retrying.

For manual setup, match the image, name, volume names, mount targets, environment variables and workspace labels in the [Setup values](profiles/networkwatch.yaml) and [Creation engine](scripts/sandbox.py).

## 4. Attach the GitHub provider (host)

Setup attaches the configured provider and waits for it. If attachment fails after creation, resume here using the selected profile's provider and a name from `openshell sandbox list`:

~~~bash
read -r -p 'Sandbox name: ' SANDBOX
read -r -p 'GitHub provider name: ' PROVIDER
openshell sandbox provider attach "$SANDBOX" "$PROVIDER" --wait
openshell sandbox provider list "$SANDBOX"
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
~~~

The provider may add rules to the effective policy. Never copy the effective `--full` policy into the base policy. After attaching/updating credentials, open a new shell or process; existing sessions may not inherit placeholders. GitHub API and transport access is scoped to the repository in [policies/networkwatch.yaml](policies/networkwatch.yaml) and the effective policy.

## 5. Enter the sandbox and initialize the agent workspace

Run the entry commands printed by setup, or select the sandbox on the host:

~~~bash
openshell sandbox list
read -r -p 'Sandbox name: ' SANDBOX
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
~~~

Inside, the workspace is the parent of `$XDG_CONFIG_HOME`. Check that the agent can write to both mounts in the [NetworkWatch profile](profiles/networkwatch.yaml).

~~~bash
id
PROJECT_WORKSPACE=$(dirname -- "$XDG_CONFIG_HOME")
printf 'Project workspace: %s\n' "$PROJECT_WORKSPACE"
cd "$PROJECT_WORKSPACE"
node --version
python3 --version
printf 'HOME=%s\nXDG_CONFIG_HOME=%s\nXDG_DATA_HOME=%s\nXDG_STATE_HOME=%s\n' \
  "$HOME" "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_STATE_HOME"
~~~

NetworkWatch configures a global GitHub credential helper for `agent`. If missing in a reused image, restore it inside the sandbox:

~~~bash
git config --global 'credential.https://github.com.helper' \
  '!f() { if [ "$1" = get ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'
~~~

The helper reads `GITHUB_TOKEN` from the provider at request time. Never hard-code or log the token. Clone the permitted HTTPS repository into a subdirectory, since mounted agent data occupies the workspace root:

~~~bash
read -r -p 'Project repository HTTPS URL: ' PROJECT_URL
git clone "$PROJECT_URL" "$PROJECT_WORKSPACE/project"
cd "$PROJECT_WORKSPACE/project"
git fetch origin
git status --short --branch
~~~

Launch OMP from the checkout or feature worktree and use the same CLI on subsequent sandboxes. The persistent mount is `/sandbox/NetworkWatch/.omp`; the image sets HOME to `/home/agent` but the gateway may resolve it differently. Check the process HOME and OMP config path before relying on restored sessions; leave `PI_CODING_AGENT_DIR` unset until verified.

For Git authentication failures, check provider readiness, a fresh process, the credential helper, token scope and the exact allowed repository endpoint. Do not log tokens.

## 6. Configure agent memory (optional)

In a fresh default-profile shell, confirm that the agent directory is on the persistent volume. The mount should point to the workspace's `/.omp` and the CLI's `config path` to its `/agent` directory.

~~~bash
findmnt -n -o TARGET -T "$HOME/.omp"
~~~

The OMP volume retains sessions across generations. To enable project-scoped long-term memory with `mnemopi`, run once inside the sandbox:

~~~bash
read -r -p 'CLI for the agent with memory support: ' AGENT_CLI
"$AGENT_CLI" config set memory.backend mnemopi
"$AGENT_CLI" config set mnemopi.scoping per-project
"$AGENT_CLI" config set mnemopi.noEmbeddings true
~~~

## 7. VS Code and SSHFS access from the host

Use host VS Code with SSHFS and run OMP inside the sandbox. Install SSHFS on the host if necessary:

~~~bash
sudo apt-get update
sudo apt-get install -y sshfs
command -v openshell
~~~

Edit `~/.ssh/config` on the host using the alias `coding-sandbox`. Replace `SANDBOX_NAME` with the name from setup and `/usr/bin/openshell` with the path from `command -v openshell` if different.

~~~sshconfig
Host coding-sandbox
    User sandbox
    ProxyCommand /usr/bin/openshell ssh-proxy --gateway-name openshell --name SANDBOX_NAME --workspace default
    ServerAliveInterval 15
    ServerAliveCountMax 3
    StrictHostKeyChecking ask
~~~

Adjust gateway `openshell` and workspace `default` if yours differ. Verify the host key through the intended gateway before accepting it. Test SFTP on the host:

~~~bash
sftp coding-sandbox
~~~

Run `pwd`, `ls` and `bye` in SFTP. Mount the workspace path from step 5:

~~~bash
read -r -p 'Sandbox workspace path: ' PROJECT_WORKSPACE
mkdir -p "$HOME/sandbox-workspace"
if ! mountpoint -q "$HOME/sandbox-workspace"; then
  sshfs "coding-sandbox:$PROJECT_WORKSPACE" "$HOME/sandbox-workspace" \
    -o reconnect,ServerAliveInterval=15,ServerAliveCountMax=3
fi
~~~

In VS Code, select File > Open Folder and open `~/sandbox-workspace/project` or the relevant worktree.

### Git dubious ownership through SSHFS

Test Git from the trusted checkout on the host:

~~~bash
git -C "$HOME/sandbox-workspace/project" status
~~~

Only if Git reports dubious ownership, allow the specific reviewed checkout:

~~~bash
git config --global --add safe.directory "$HOME/sandbox-workspace/project"
~~~

Add other specific, trusted worktrees only as needed. To unmount:

~~~bash
fusermount3 -u "$HOME/sandbox-workspace"
~~~

A disconnected SSHFS mount does not mean files or Git history were deleted.

## 8. Inspect, export, and update policy

From the host checkout, distinguish the base policy (`policies/networkwatch.yaml` for NetworkWatch) from the effective policy, which may include provider permissions:

~~~bash
# Host: inspect current base, effective policy, and revisions.
openshell policy get "$SANDBOX" --base
openshell policy get "$SANDBOX" --full
openshell policy list "$SANDBOX"
~~~

Export the current base policy, stripping OpenShell's metadata header:

~~~bash
openshell policy get "$SANDBOX" --base \
  | sed '1,/^---$/d' \
  > "./policy-export.yaml"

head -n 12 "./policy-export.yaml"
~~~

Confirm the export is nonempty YAML starting with `version: 1`, then review and apply the intended base policy:

~~~bash
openshell policy set "$SANDBOX" \
  --policy "./policies/networkwatch.yaml" \
  --wait
openshell policy list "$SANDBOX"
~~~

Do not apply the NetworkWatch policy to exploratory or any connected policy to security testing. Refresh the host checkout with `git pull --ff-only`, select the intended sandbox with `openshell sandbox list` and preserve unrelated approved local changes. Network-only updates do not require rebuilding the image. Inspect denials with `openshell logs "$SANDBOX"`; authorize only specific endpoints/binaries, not unrestricted egress, broad GitHub permissions or weaker Landlock for dependency downloads.

### OMP Anthropic API access

The connected policies grant `/usr/local/bin/omp` access to `api.anthropic.com:443` through `allow_api_anthropic_com_443`. This grants host/port access, not credentials or a specific authentication path/method. `platform.claude.com` is not allowed; OMP versions using it for OAuth refresh may require reauthentication. Complete browser authorization at `claude.ai` on the host. Codex subscription auth/inference uses `auth.openai.com` and `chatgpt.com`; direct API-key access to `api.openai.com` is not included.

On an existing sandbox, export its base policy as above, add only the intended rule under `network_policies` and preserve other approved changes. Apply and check:

~~~bash
openshell policy set "$SANDBOX" --policy ./policy-export.yaml --wait
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
~~~

Open a fresh shell and verify login with the intended account. API reachability alone does not prove successful authentication; verify account login on the intended gateway.

### OMP Codex client-version discovery

OMP's release version differs from the Codex client version reported to OpenAI. OMP 19.6.1 reads `https://registry.npmjs.org/@openai/codex/latest`; a failed lookup or cache write may fall back to an older bundled version and miss newer models.

The base policy allows only GET to that exact npm path for `/usr/local/bin/omp`, leaving Node.js npm access unchanged. No publishing, extra npm paths or fixed `PI_AI_CODEX_CLIENT_VERSION` is needed. See [OMP version discovery (19.6.1)](https://github.com/can1357/oh-my-pi/blob/v19.6.1/packages/catalog/src/wire/codex-version.ts). For existing sandboxes, review and apply the network-only change as above.

Open a fresh shell, remove temporary overrides (including from shell startup files), then launch OMP:

~~~bash
unset PI_AI_CODEX_CLIENT_VERSION
omp
~~~

Allow the background lookup to complete, exit normally, and inspect the default profile's cache without reading authentication files:

~~~bash
for cache in "$HOME/.omp/agent/codex-client-version.json" \
    "${XDG_CACHE_HOME:-$HOME/.cache}/omp/codex-client-version.json"; do
  if [ -f "$cache" ]; then
    printf '%s\n' "$cache"
    cat "$cache"
  fi
done
~~~

OMP 19.6.1 retains the version for the process life and refreshes when the record is absent or over six hours old. The default non-XDG record lives on the persistent OMP volume; an explicitly migrated XDG cache must also be writable. Check the version and `checkedAt`, then start a new process to refresh/list the subscription catalog:

~~~bash
omp models refresh openai-codex
omp models openai-codex
~~~

Success: a current cache record without overrides and discovery of models available to the signed-in account. Availability depends on the account/backend. If stale or missing, inspect host logs with `openshell logs "$SANDBOX"`, verify the actual binary (`readlink -f "$(command -v omp)"`) and check cache permissions. Do not widen npm access or weaken filesystem policy. Validate on the running gateway.

## 9. Optional: sandbox-local PostgreSQL 18 development database

NetworkWatch pins `postgresql-18` and `postgresql-client-18` to `18.7-1.pgdg24.04+2` from the PostgreSQL Global Development Group Ubuntu 24.04 (`noble-pgdg`) repository, verifies the signing key, disables automatic cluster creation and adds `/usr/lib/postgresql/18/bin` to `PATH`. PostgreSQL does not start or initialize automatically.

### Verify the image and initialize a disposable cluster

Rebuild and recreate to obtain the binaries; repository changes do not update existing sandboxes. As `agent` (not root) inside the rebuilt sandbox, initialize an empty disposable database and verify the running version with `postgres --version`. Do not mount host databases or Docker sockets, add privileged services or use production secrets.

Official PostgreSQL package instructions: https://www.postgresql.org/download/linux/ubuntu/

~~~bash
command -v initdb
command -v pg_ctl
postgres --version

umask 077
export PGDATA=/tmp/project-pgdata

initdb -D "$PGDATA" \
  --username=agent \
  --encoding=UTF8 \
  --locale=C \
  --auth-local=peer \
  --auth-host=scram-sha-256

pg_ctl -D "$PGDATA" \
  -l "$PGDATA/server.log" \
  -o "-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp -c dynamic_shared_memory_type=mmap" \
  -w start

psql -h /tmp -U agent -d postgres \
  -c "CREATE DATABASE project_dev;"

psql -h /tmp -U agent -d project_dev \
  -c "SELECT current_user, current_database(), version();"
~~~

## 10. Troubleshooting and maintenance

| Symptom | Check |
| --- | --- |
| ImagePullFailed or missing image | Build the exact gateway-visible tag; remote gateways need an accessible registry |
| Driver-config/volume admission rejected | Driver config support, approved volume labels and intended volumes; do not bypass controls |
| Cannot write to volume | Non-root agent ownership/writability; rebuild image or initialize volume as owner |
| GitHub authorization fails | Provider readiness, fresh process, credential helper, token scope and repository policy |
| npm audit receives 403 policy_denied | Registry access does not necessarily allow audit endpoints; document the incomplete audit |
| SSH/SFTP fails | Sandbox running, gateway/workspace, CLI path, host key and ProxyCommand |
| SSHFS Explorer stale | Refresh Explorer, check mount and selected worktree |
| PostgreSQL missing | Rebuild, verify deployed image and PATH |
| PostgreSQL cannot start | Writable paths, process/shared-memory restrictions, 5432 conflicts and memory limit before policy changes |
| Host database tests needed | Use approved project host-side test procedure and credentials |

Useful host commands:

~~~bash
openshell sandbox list
openshell sandbox get "$SANDBOX"
openshell logs "$SANDBOX"
openshell policy list "$SANDBOX"
openshell sandbox provider list "$SANDBOX"
~~~

Before retiring a sandbox, unmount SSHFS, save Git work and confirm other sandboxes are not using its volumes. Sandbox deletion, volume removal and host database resets require separate decisions.

## References

- NVIDIA OpenShell sandbox management: https://docs.nvidia.com/openshell/latest/sandboxes/manage-sandboxes
- NVIDIA OpenShell provider attachment: https://docs.nvidia.com/openshell/dev/how-it-works/providers/profiles
- NVIDIA OpenShell sandbox policy management: https://docs.nvidia.com/openshell/latest/sandboxes/policies
- PostgreSQL Ubuntu packages: https://www.postgresql.org/download/linux/ubuntu/
