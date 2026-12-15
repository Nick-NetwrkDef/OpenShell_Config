# OpenShell AI Coding Sandboxes

Create profile-driven AI coding sandboxes on a Linux workstation with NVIDIA OpenShell. The default NetworkWatch profile retains its PostgreSQL/AWS development tooling, OMP state and GitHub provider. Exploratory sandboxes use OMP and general development tools without project credentials or persistent volumes. Security-testing sandboxes are configured for zero external workload egress and contain only local tools.

## Files and responsibilities

| File | Purpose |
| --- | --- |
| [create-sandbox.sh](create-sandbox.sh) / [scripts/sandbox.py](scripts/sandbox.py) | Host entry point and validated profile-driven creation engine. |
| [profiles/](profiles/) | Profile definitions for naming, image target, workspace, resources, provider, policy and volumes. |
| [policies/exploratory.yaml](policies/exploratory.yaml) | Separate exploratory policy without GitHub access. |
| [policies/security-testing.yaml](policies/security-testing.yaml) | Explicit empty network allowlist, restricted filesystem, hard-requirement Landlock. |
| [Dockerfile](Dockerfile) | Shared Ubuntu 24.04 tooling, exploratory, development and offline security-testing targets, and the default NetworkWatch target with PostgreSQL 18.7 and AWS CLI. |
| [policies/networkwatch.yaml](policies/networkwatch.yaml) | Current checked-in base OpenShell policy; scoped GitHub, npm, Python, model, and documentation endpoints |
| [npm_registry_policy.txt](npm_registry_policy.txt) | Historical example commands for adjusting npm network access; uses the sandbox selected on the host |

**NetworkWatch image status:** The default Dockerfile target installs PostgreSQL 18.7 server/client binaries, but disables automatic cluster creation. A sandbox built from this image can initialize a *separate, disposable* development database; PostgreSQL is not automatically initialized or started. Existing sandboxes must be recreated from the updated image to receive these binaries.

### Security boundaries

- **Inside OpenShell:** The coding agent can edit project source, use its approved network providers, run builds and ordinary tests, and (once configured) administer a *sandbox-local synthetic* PostgreSQL database.
- **Outside OpenShell:** The host operator manages Docker, host databases, and staging and production credentials. Keep the Docker socket, host sudo access, and host database credentials outside the sandbox.
- Keep production credentials, signing secrets, and real client data out of this repository and out of the sandbox development database.
- Changes to this repository's Dockerfile or policy affect **newly built/recreated** sandboxes (policy changes can also be applied to a running sandbox with the CLI). Do not mistake a repository edit for a deployed configuration.

## Create a sandbox

Run these commands on the Linux host that runs your OpenShell gateway and Docker daemon. For a first checkout:

~~~bash
git clone https://github.com/Nick-NetwrkDef/OpenShell_Config.git
cd OpenShell_Config
~~~

If you already have a checkout, open it in its current location and run `git pull --ff-only`. If its remote URL is outdated, update it first with `git remote set-url origin https://github.com/Nick-NetwrkDef/OpenShell_Config.git`.

From the checkout, ensure host Python 3.9+ and PyYAML are installed (Ubuntu/Debian):

~~~bash
sudo apt-get install python3-yaml
~~~

List profiles or preview the full command plan without contacting Docker or OpenShell:

~~~bash
./create-sandbox.sh --list-profiles
./create-sandbox.sh --profile networkwatch --number 10 --dry-run
./create-sandbox.sh --profile exploratory --name python-lab --dry-run
~~~

Create a NetworkWatch sandbox using the existing interactive workflow:

~~~bash
./create-sandbox.sh
~~~

Enter the next sandbox number, for example **9**. The script performs steps 1–4, then prints the full sandbox name and the commands for step 5. You can also pass `--profile networkwatch --number 9` directly.

For a general-purpose environment:

~~~bash
./create-sandbox.sh --profile exploratory --name python-lab
# Optional resource overrides:
./create-sandbox.sh --profile exploratory --name ai-lab --cpu 4 --memory 8Gi
~~~

Exploratory sandboxes have no attached GitHub provider, no named volumes, and no GitHub network rules. Their workspace is `/sandbox/workspace`; save/export any important files before deleting the sandbox. They can coexist with NetworkWatch without taking its volumes. See [creating profiles](docs/creating-profiles.md) to configure additional projects.

## Offline security testing

~~~bash
./create-sandbox.sh --profile security-testing --name local-lab --dry-run
./create-sandbox.sh --profile security-testing --name local-lab
~~~

This profile is designed for local security research with synthetic or authorized
test inputs. It has no OMP or cloud API access, no providers, no named volumes or
host bind mounts, and no GitHub or dependency registry permissions. It includes
local Python, Node.js, Git, compiler tools, OpenSSL, jq, file and binutils. Only
the dedicated workspace, temporary directory and null device are writable under
the configured filesystem policy; hard-requirement Landlock prevents silently
falling back to unenforced filesystem rules.

The image build runs on the host and downloads packages; the external-access
restriction applies to the workload after sandbox creation, not the image build
or OpenShell management channel. OpenShell is not a physical air gap: the
sandbox can use local processes and the gateway retains management access.
A permissive global policy, later policy update or approved network request can
invalidate this boundary. Inspect the gateway's global policy before creation;
never approve network requests or attach providers to this profile. The setup
engine checks the effective policy after creation and refuses to print an entry
command if it cannot confirm the restricted configuration.

See [offline validation](docs/security-testing.md) before using this profile with
untrusted inputs. For workloads requiring a genuine air gap or hostile malware
analysis use dedicated disposable isolated infrastructure with independent
network enforcement, not solely this sandbox profile.

The numbered guide below describes the **NetworkWatch** workflow; the other
profiles skip the GitHub attachment, clone, named-volume and PostgreSQL setup
instructions.

## 1. Host prerequisites

Run the setup as your normal user on the Linux host.

- Docker Engine and a working OpenShell gateway, with the OpenShell CLI installed.
- Git to clone the public OpenShell_Config repository over HTTPS. The separate project checkout in step 5 uses the attached GitHub provider.
- SSH/SFTP and SSHFS on the host if you use the optional VS Code workflow in step 7.
- For NetworkWatch, a GitHub credential provider configured in the active workspace. Its name must match the `provider` value in [profiles/networkwatch.yaml](profiles/networkwatch.yaml).
- If using named Docker volumes through **--driver-config-json**, the gateway/driver must permit that driver configuration and admit those volumes. Some OpenShell versions require explicit operator authorization/labels. Do not bypass resource admission.

~~~bash
docker version
openshell --version
openshell status
openshell sandbox list
openshell provider list
~~~

Use the host checkout from the instructions above. Review the Dockerfile and policies/networkwatch.yaml before building.

## 2. Build a new sandbox image (host)

The script builds the checked-in Dockerfile, then starts a temporary container to verify the agent user, both coding agent CLIs, Node.js, Python, Git, and PostgreSQL. The build uses the local image tag defined at the top of the script. For manual setup, use the same tag and commands. [Profile settings](profiles/networkwatch.yaml) · [Creation engine](scripts/sandbox.py)

Rebuild and recreate the sandbox to pick up package changes. Some upstream packages and installers can change between builds. Record the image digest if you need to reproduce a particular environment.

## 3. Create a coding sandbox (host)

The script creates a detached sandbox with 3 CPUs, 6 GiB of memory, and the checked-in base policy. Two named Docker volumes preserve existing agent data and OMP session history across sandbox generations. The legacy `networkwatch-kilo-data` name is retained intentionally for existing XDG data; `networkwatch-omp-data` is unchanged. The Kilo-only configuration volume is no longer mounted and is not deleted. The new sandbox prefix is `openshell-networkwatch` and image tag is `openshell-networkwatch:dev`. Existing sandbox names, images and volumes are not renamed or deleted by setup. Run only one sandbox at a time with these writable volumes. If a previous sandbox is using one, setup reports the container name and exits. Save your work and stop that sandbox before retrying.

For manual setup, use the same image, sandbox naming pattern, and volume names defined at the top of the script. The creation command lists the exact mount targets, environment variables, and workspace labels. [Setup values](profiles/networkwatch.yaml) · [Creation engine](scripts/sandbox.py)

The gateway must admit the named volumes and be able to resolve the image tag. A remote gateway needs access to the image through an authorized registry.

## 4. Attach the GitHub provider (host)

Setup attaches the configured provider and waits for it to take effect. If the sandbox was created and attachment failed, resume here. Use the sandbox name from `openshell sandbox list` and the provider name configured in the selected profile.

~~~bash
read -r -p 'Sandbox name: ' SANDBOX
read -r -p 'GitHub provider name: ' PROVIDER
openshell sandbox provider attach "$SANDBOX" "$PROVIDER" --wait
openshell sandbox provider list "$SANDBOX"
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
~~~

OpenShell's effective policy can include provider-added entries in addition to policies/networkwatch.yaml. **Do not copy the effective --full policy back into the base policy.**

After attaching or updating credentials, open a **new sandbox shell/process**. Existing sessions need not inherit newly attached credential placeholders.

The checked-in base policy scopes GitHub repository API and Git transport access to the project repository listed in [policies/networkwatch.yaml](policies/networkwatch.yaml). Public visibility lets you clone **OpenShell_Config** on the host without GitHub credentials. Inside the sandbox, the effective OpenShell policy still governs GitHub access.

## 5. Enter the sandbox and initialize the agent workspace

On the host, run the two commands printed at the end of setup. If you are returning in a fresh host shell, select the sandbox again:

~~~bash
openshell sandbox list
read -r -p 'Sandbox name: ' SANDBOX
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
~~~

Inside the sandbox, locate the workspace and inspect the environment. The parent directory of `$XDG_CONFIG_HOME` is the workspace. Check that the agent user can write to the two mount targets in the [NetworkWatch profile](profiles/networkwatch.yaml).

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

The Dockerfile already configures the GitHub credential helper globally for **agent**. If inspecting a reused image reveals it is missing, recreate the helper **inside the sandbox** as follows; do not enter or log the token itself:

~~~bash
git config --global 'credential.https://github.com.helper' \
  '!f() { if [ "$1" = get ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'
~~~

The helper reads **GITHUB_TOKEN** from the attached provider at request time; it must not be replaced with a hard-coded token.

For a new checkout, enter the HTTPS clone URL allowed by the base policy. Clone into a subdirectory because the workspace root already contains mounted agent data.

~~~bash
read -r -p 'Project repository HTTPS URL: ' PROJECT_URL
git clone "$PROJECT_URL" "$PROJECT_WORKSPACE/project"
cd "$PROJECT_WORKSPACE/project"
git fetch origin
git status --short --branch
~~~

Launch your coding agent from the project checkout or feature worktree where you want to edit files. On subsequent sandboxes, use the same CLI command. The creation engine preserves the existing mount at `/sandbox/NetworkWatch/.omp`. Verify the actual sandbox process HOME and OMP config path point to that volume before relying on restored sessions; the image sets HOME to `/home/agent` and the gateway may resolve it differently at runtime. Leave `PI_CODING_AGENT_DIR` unset until the effective configuration has been checked.

If Git authentication fails, verify provider readiness, a fresh process, the credential helper, and the exact allowed repository endpoint. Avoid logging token values.

## 6. Configure agent memory (optional)

In a fresh sandbox shell with the default profile, verify that the agent directory is on the volume. The first command should print the workspace home followed by `/.omp`. The CLI's `config path` should print the same path followed by `/agent`.

~~~bash
findmnt -n -o TARGET -T "$HOME/.omp"
~~~

The agent volumes persist sessions across sandbox generations. For the bundled agent that supports the `mnemopi` backend, you can also enable project-scoped long-term memory. Run these commands once inside the sandbox, entering that agent’s CLI command at the prompt:

~~~bash
read -r -p 'CLI for the agent with memory support: ' AGENT_CLI
"$AGENT_CLI" config set memory.backend mnemopi
"$AGENT_CLI" config set mnemopi.scoping per-project
"$AGENT_CLI" config set mnemopi.noEmbeddings true
~~~

## 7. VS Code and SSHFS access from the host

Use SSHFS to open sandbox files in the host’s VS Code. Run the coding agent inside the sandbox shell.

Install SSHFS on the **host** if necessary:

~~~bash
sudo apt-get update
sudo apt-get install -y sshfs
command -v openshell
~~~

Edit **~/.ssh/config** on the host. Use a local SSH alias such as `coding-sandbox`. Replace `SANDBOX_NAME` in the proxy command with the actual name printed by setup. The ProxyCommand path below assumes **openshell** is installed at **/usr/bin/openshell**; replace it with the path printed by command -v openshell when different.

~~~sshconfig
Host coding-sandbox
    User sandbox
    ProxyCommand /usr/bin/openshell ssh-proxy --gateway-name openshell --name SANDBOX_NAME --workspace default
    ServerAliveInterval 15
    ServerAliveCountMax 3
    StrictHostKeyChecking ask
~~~

The gateway name **openshell** and workspace **default** are the original values; update them if your installed OpenShell gateway uses different names. Verify the host key through the intended OpenShell gateway before accepting it.

Test SFTP **from the host**:

~~~bash
sftp coding-sandbox
~~~

In SFTP, run `pwd` and `ls` to verify access, then `bye` to return to the host. Use the workspace path printed inside the sandbox in step 5 as the remote directory:

~~~bash
read -r -p 'Sandbox workspace path: ' PROJECT_WORKSPACE
mkdir -p "$HOME/sandbox-workspace"
if ! mountpoint -q "$HOME/sandbox-workspace"; then
  sshfs "coding-sandbox:$PROJECT_WORKSPACE" "$HOME/sandbox-workspace" \
    -o reconnect,ServerAliveInterval=15,ServerAliveCountMax=3
fi
~~~

In VS Code, choose **File > Open Folder** and open `~/sandbox-workspace/project`, or select the appropriate directory for an existing checkout or worktree.

### Git dubious ownership through SSHFS

First test Git in the actual trusted checkout on the host:

~~~bash
git -C "$HOME/sandbox-workspace/project" status
~~~

**Only if Git reports dubious ownership**, add that one reviewed checkout to the host user's safe-directory list:

~~~bash
git config --global --add safe.directory "$HOME/sandbox-workspace/project"
~~~

Add other **specific, trusted worktree directories** as needed.

To unmount later (host):

~~~bash
fusermount3 -u "$HOME/sandbox-workspace"
~~~

Do not assume a disconnected SSHFS view means sandbox files or Git history were deleted.

## 8. Inspect, export, and update policy

Run the host commands below from your OpenShell_Config checkout. The checked-in **policies/networkwatch.yaml** is a **base policy**. Providers may add separate permissions to the running **effective policy**.

~~~bash
# Host: inspect current base, effective policy, and revisions.
openshell policy get "$SANDBOX" --base
openshell policy get "$SANDBOX" --full
openshell policy list "$SANDBOX"
~~~

To export the current base policy into editable YAML, strip OpenShell's metadata header and inspect the result:

~~~bash
openshell policy get "$SANDBOX" --base \
  | sed '1,/^---$/d' \
  > "./policy-export.yaml"

head -n 12 "./policy-export.yaml"
~~~

Check that the exported file begins with actual policy YAML such as **version: 1**, not a metadata banner, and that it is nonempty before applying it.

After review, apply an edited base policy:

~~~bash
openshell policy set "$SANDBOX" \
  --policy "./policies/networkwatch.yaml" \
  --wait
openshell policy list "$SANDBOX"
~~~

Network rules are deliberately scoped. Do not expand GitHub access, allow unrestricted outbound networking, or relax Landlock simply to get a dependency download to work. Review and authorize specific missing endpoints/binaries. Use **openshell logs "$SANDBOX"** to investigate policy denials.

### OMP Anthropic API access

Both connected policies (NetworkWatch and exploratory) include `allow_api_anthropic_com_443`, scoped to `/usr/local/bin/omp` and `api.anthropic.com:443`. This is the requested host/port-level permission, not a restriction to a particular authentication path or HTTP method. It does not grant credentials. Both connected policies also permit OMP POST requests to `https://platform.claude.com/v1/oauth/token` for the subscription refresh flow in [OMP 19.6.1](https://github.com/can1357/oh-my-pi/blob/v19.6.1/packages/catalog/src/compat/rules/auth/anthropic.kdl). Complete browser authorization at `claude.ai` on the host, outside the sandbox. Codex subscription login and inference remain scoped to `auth.openai.com` and `chatgpt.com`; direct OpenAI API-key access to `api.openai.com` is not included. Neither connected policy has been validated with actual account login on the gateway.

For an existing sandbox, export its current **base** policy using the procedure above, review and add only the new rule under `network_policies` (preserving unrelated approved changes), then apply the reviewed file:

~~~bash
openshell policy set "$SANDBOX" --policy ./policy-export.yaml --wait
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
~~~

Do not apply a connected policy to an offline security-testing sandbox or the NetworkWatch base policy to an exploratory sandbox. Open a fresh shell and verify OMP authentication with the intended account; API reachability alone does not prove successful authentication.

### OMP Codex client-version discovery

OMP's own release version is separate from the Codex client version it reports to OpenAI. In OMP 19.6.1, automatic discovery reads `https://registry.npmjs.org/@openai/codex/latest`; if discovery or cache persistence fails, OMP can fall back to an older bundled client version and miss newer Codex models.

The base policy grants `/usr/local/bin/omp` only a GET request to that exact npm metadata path. The existing Node.js npm rule is unchanged. No package publishing, additional npm paths for OMP, or fixed `PI_AI_CODEX_CLIENT_VERSION` override is needed by this rule. See [OMP version discovery (19.6.1)](https://github.com/can1357/oh-my-pi/blob/v19.6.1/packages/catalog/src/wire/codex-version.ts).

For an existing sandbox, update your host checkout with `git pull --ff-only`, select the intended sandbox using `openshell sandbox list`, and review its current base policy against the checked-in policy (preserve any other approved local changes). Then apply the reviewed base policy using the host commands above. A network-only change does not require an image rebuild.

In a fresh sandbox shell, remove any temporary client-version override (including any export previously added to shell startup files) and launch OMP:

~~~bash
unset PI_AI_CODEX_CLIENT_VERSION
omp
~~~

Allow the background version lookup to complete in the running OMP process, then exit OMP normally. For the default OMP profile, check the cache record without reading authentication files:

~~~bash
for cache in "$HOME/.omp/agent/codex-client-version.json" \
    "${XDG_CACHE_HOME:-$HOME/.cache}/omp/codex-client-version.json"; do
  if [ -f "$cache" ]; then
    printf '%s\n' "$cache"
    cat "$cache"
  fi
done
~~~

OMP 19.6.1 keeps the resolved version for the life of a process and attempts background refresh when the record is absent or more than six hours old. The default non-XDG record is under the persistent OMP volume; an explicitly migrated XDG cache must also be writable. Check the record's version and `checkedAt` timestamp, then start a new OMP process to refresh and list the subscription catalog:

~~~bash
omp models refresh openai-codex
omp models openai-codex
~~~

Success means a current cache record is written automatically with no version override, and models available to the signed-in Codex account are discovered. Model availability still depends on the account and backend. If the record is missing or stale, inspect `openshell logs "$SANDBOX"` on the host for npm request denials, and check the actual executable path (`readlink -f "$(command -v omp)"`) and cache directory permissions inside the sandbox. Do not widen npm access or relax filesystem policy blindly. This procedure requires validation on the actual running gateway.

## 9. Optional: sandbox-local PostgreSQL 18 development database

The checked-in Dockerfile already installs **postgresql-18** and **postgresql-client-18** from the PostgreSQL Global Development Group's Ubuntu 24.04 (**noble-pgdg**) repository, verifies its signing key, disables automatic cluster creation, and adds `/usr/lib/postgresql/18/bin` to **PATH**. It does **not** initialize or start a database. These commands use a disposable cluster inside the sandbox.

### Verify the image and initialize a disposable cluster

Build a new image from this Dockerfile and create a new sandbox to obtain PostgreSQL 18; merely updating the repository does not modify an existing sandbox. Verify the binaries and initialize a disposable database **inside the rebuilt sandbox as agent**, not root. Do **not** add a Docker socket, privileged service, host database mounts, or production secrets.

Official PostgreSQL package instructions: https://www.postgresql.org/download/linux/ubuntu/

Run inside the sandbox:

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

This initializes an **empty** local database. The Dockerfile pins both PostgreSQL packages to `18.7-1.pgdg24.04+2`. Verify the running image with `postgres --version`.

## 10. Troubleshooting and maintenance

| Symptom | Check |
| --- | --- |
| ImagePullFailed or missing image | Build the exact image tag visible to the local gateway; remote gateways need an accessible registry image |
| Driver-config/volume admission rejected | Confirm gateway driver config support, approved volume labels, and intended named volumes; do not relax controls blindly |
| Cannot write to an agent volume | Ensure the volume target directories are owned/writable by the non-root **agent**; rebuild image or initialize volume as owner |
| GitHub authorization fails | Provider attachment/readiness, fresh sandbox process, helper, token scope, and exact repository-specific policy |
| npm audit receives 403 policy_denied | Registry access is not necessarily granted to audit endpoints; document the incomplete audit rather than claiming clean dependencies |
| SSH/SFTP fails | Confirm sandbox is running, gateway/workspace names, OpenShell binary path, SSH host key, and ProxyCommand |
| SSHFS Explorer appears stale | Refresh Explorer; check SSHFS mount and selected worktree |
| PostgreSQL executable missing | Rebuild the image from the checked-in Dockerfile, verify the running sandbox uses the updated image, and check `PATH` |
| PostgreSQL cannot start | Check sandbox writable paths, process/shared-memory restrictions, 5432 conflicts, and memory limit before adjusting policy |
| Host database tests needed | Use the project’s host-side test procedure with its approved credentials |

Useful commands on the host:

~~~bash
openshell sandbox list
openshell sandbox get "$SANDBOX"
openshell logs "$SANDBOX"
openshell policy list "$SANDBOX"
openshell sandbox provider list "$SANDBOX"
~~~

When retiring a sandbox, first unmount SSHFS, preserve any necessary Git work, and confirm that named volumes are not in use by another sandbox. Sandbox deletion, volume removal, and host database reset are **different operations**; never assume one authorizes another.

## References

- NVIDIA OpenShell sandbox management: https://docs.nvidia.com/openshell/latest/sandboxes/manage-sandboxes
- NVIDIA OpenShell provider attachment: https://docs.nvidia.com/openshell/dev/how-it-works/providers/profiles
- NVIDIA OpenShell sandbox policy management: https://docs.nvidia.com/openshell/latest/sandboxes/policies
- PostgreSQL Ubuntu packages: https://www.postgresql.org/download/linux/ubuntu/
