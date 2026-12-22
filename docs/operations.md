# Sandbox operations

[All profiles](../README.md) · [GitHub access](github.md) · [Create a profile](creating-profiles.md)

[Troubleshooting](#troubleshoot-setup) · [Policy changes](#update-a-policy) · [Git](#git-authentication) · [OMP storage](#check-omp-storage) · [OMP login](#troubleshoot-omp-login-and-model-discovery) · [VS Code](#edit-files-with-vs-code)

## Find and inspect a sandbox

On the **host**, choose the sandbox once per terminal. The commands below reuse `$SANDBOX`. Use Ctrl+C to exit streaming logs.

```bash
openshell sandbox list
read -r -p 'Sandbox name: ' SANDBOX
openshell sandbox get "$SANDBOX"
openshell sandbox provider list "$SANDBOX"
openshell policy get "$SANDBOX" --full
openshell logs "$SANDBOX"
```

If the sandbox already exists and its policy looks right, reconnect from the host.

```bash
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
```

## Troubleshoot setup

| Symptom | Check first |
| --- | --- |
| Missing PyYAML | On Ubuntu or Debian run `sudo apt-get install python3-yaml` on the host. |
| Image missing or `ImagePullFailed` | Compare the profile tag with the image available to the gateway. A remote gateway needs an accessible, authorized registry. |
| Volume admission rejected | Check driver support, workspace and required volume labels with the gateway operator. Keep admission controls enabled. |
| Volume busy or unwritable | Save work before stopping the current owner. Check the mount target and the non-root agent's permissions. |
| GitHub authorization fails | [Check the provider and reopen your shell](github.md#recover-a-failed-attachment). |
| npm audit denied | Package downloads and audit requests use different methods. Check the denied endpoint and report any incomplete audit. |
| PostgreSQL missing or fails to start | Check the NetworkWatch image, PATH, data directory permissions, memory limits and port 5432. |
| SSHFS or SFTP fails | Check the sandbox name, CLI path, gateway, workspace and host key. Refresh the mount and VS Code Explorer. |

**Before deleting a sandbox**, save your work to a remote branch or export it, unmount SSHFS and identify any volumes you need to retain.
Local commits disappear with the checkout. The setup script does not delete sandboxes or volumes.

## Update a policy

A [Dockerfile](../Dockerfile) change requires a new image and sandbox. Record the image digest if you need to reproduce a build.
You can apply network changes to a running sandbox. Editing a YAML file in Git alone leaves the running policy unchanged.

On the **host**, inspect the selected sandbox's base policy and effective policy. The effective copy can include provider grants. Never save it as the base policy.

```bash
openshell policy get "$SANDBOX" --base
openshell policy get "$SANDBOX" --full
openshell policy list "$SANDBOX"
```

To edit a copy of the current base policy, export it outside the checkout. This example skips the CLI header and starts at the first top-level `version` field.

```bash
POLICY_FILE=$(mktemp)
openshell policy get "$SANDBOX" --base | awk '/^version: / { show=1 } show' > "$POLICY_FILE"
head -n 12 "$POLICY_FILE"
```

Stop if the export is empty or does not start with the expected `version: 1`. Review the CLI output format before continuing.
Edit the file with `nano "$POLICY_FILE"`. Compare against the matching [project policy](../policies/) and preserve other approved rules.
Keep each grant specific to the intended endpoint and executable. Never add network access to security testing.

After reviewing the complete replacement, apply it to the same sandbox.

```bash
openshell policy set "$SANDBOX" --policy "$POLICY_FILE" --wait
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
```

For future sandboxes, put reviewed changes in the matching project YAML. See [OpenShell policy management](https://docs.nvidia.com/openshell/latest/how-it-works/policies/manage-policies).

## Git authentication

NetworkWatch configures its repository-specific Git credential helper in system configuration, independent of `HOME`. Older NetworkWatch images configured it under the build-time home directory; the gateway may change the runtime home.

If an older NetworkWatch sandbox cannot authenticate, restore the helper **inside that sandbox** without recreating it.

```bash
git config --global 'credential.https://github.com/Nick-NetwrkDef/NetworkWatch.git.helper' \
  '!f() { if [ "$1" = get ] && [ -n "${GITHUB_TOKEN:-}" ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'

GIT_TERMINAL_PROMPT=0 git ls-remote https://github.com/Nick-NetwrkDef/NetworkWatch.git HEAD
```

For the website and generic development images, restore a missing helper inside the corresponding sandbox:

```bash
git config --global 'credential.https://github.com.helper' \
  '!f() { if [ "$1" = get ]; then printf "username=x-access-token\npassword=%s\n" "$GITHUB_TOKEN"; fi; }; f'
```

The helper reads the provider's `GITHUB_TOKEN` at request time. Never print the token.

## Check OMP storage

**Inside the sandbox**, compare the OMP config path and mount target with the selected profile.

```bash
printf 'HOME=%s\nXDG_CONFIG_HOME=%s\n' "$HOME" "$XDG_CONFIG_HOME"
omp config path
findmnt -n -o TARGET -T "$HOME/.omp"
```

NetworkWatch mounts `/sandbox/NetworkWatch/.omp`. The website mounts `/sandbox/Homelab-Website/.omp`.
Check that OMP uses the intended volume's `agent` directory before relying on saved sessions.
If the paths differ, check the actual home directory and config path before setting `PI_CODING_AGENT_DIR`.

For optional project-scoped memory on an OMP version that supports `mnemopi`, run once in that project sandbox.

```bash
omp config set memory.backend mnemopi
omp config set mnemopi.scoping per-project
omp config set mnemopi.noEmbeddings true
```

## Troubleshoot OMP login and model discovery

The connected base policies allow OMP to reach `api.anthropic.com`, `auth.openai.com` and `chatgpt.com`.
Complete browser authorization on the host. Anthropic clients that refresh through `platform.claude.com` may require another login.
The Codex subscription rules exclude direct API-key access to `api.openai.com`.

[OMP 19.6.1](https://github.com/can1357/oh-my-pi/blob/v19.6.1/packages/catalog/src/wire/codex-version.ts)
looks up the Codex client version with a GET to `registry.npmjs.org/@openai/codex/latest`.
A failed lookup or cache write can leave newer models missing. That release refreshes an absent or six-hour-old record when a new process starts.

In a fresh sandbox shell, remove any fixed version override from your startup files and run:

```bash
unset PI_AI_CODEX_CLIENT_VERSION
omp
```

Wait for the lookup, exit OMP, then check the version and `checkedAt` without opening credential files.

```bash
for cache in "$HOME/.omp/agent/codex-client-version.json" \
    "${XDG_CACHE_HOME:-$HOME/.cache}/omp/codex-client-version.json"; do
  if [ -f "$cache" ]; then
    printf '%s\n' "$cache"
    cat "$cache"
  fi
done
```

```bash
omp models refresh openai-codex
omp models openai-codex
```

If the record is stale, check cache permissions, the executable path with `readlink -f "$(command -v omp)"` and the host logs. Model availability also depends on your account.

## Edit files with VS Code

Use host VS Code with SSHFS and run OMP inside the sandbox. Install SSHFS on the host if necessary:

```bash
sudo apt-get update
sudo apt-get install -y sshfs
command -v openshell
```

Edit `~/.ssh/config` on the host using the alias `coding-sandbox`. Replace `SANDBOX_NAME` with the name from setup and `/usr/bin/openshell` with the path from `command -v openshell` if different.

```sshconfig
Host coding-sandbox
    User sandbox
    ProxyCommand /usr/bin/openshell ssh-proxy --gateway-name openshell --name SANDBOX_NAME --workspace default
    ServerAliveInterval 15
    ServerAliveCountMax 3
    StrictHostKeyChecking ask
```

Adjust gateway `openshell` and workspace `default` if yours differ. Verify the host key through the intended gateway before accepting it. Test SFTP on the host:

```bash
sftp coding-sandbox
```

Run `pwd`, `ls` and `bye` in SFTP. Mount the absolute workspace path from your [profile](../profiles/), such as `/sandbox/Homelab-Website`. Use a separate mount point for each active sandbox.

```bash
read -r -p 'Sandbox workspace path: ' PROJECT_WORKSPACE
mkdir -p "$HOME/sandbox-workspace"
if ! mountpoint -q "$HOME/sandbox-workspace"; then
  sshfs "coding-sandbox:$PROJECT_WORKSPACE" "$HOME/sandbox-workspace" \
    -o reconnect,ServerAliveInterval=15,ServerAliveCountMax=3
fi
```

In VS Code, select File > Open Folder and open `~/sandbox-workspace/NetworkWatch` for NetworkWatch or `~/sandbox-workspace/project` for the website. For exploratory, open `~/sandbox-workspace` directly.

### Git dubious ownership through SSHFS

Test Git from the trusted checkout on the host:

```bash
REPO_DIR="$HOME/sandbox-workspace/NetworkWatch" # for the website, use "$HOME/sandbox-workspace/project"
git -C "$REPO_DIR" status
```

Only if Git reports dubious ownership, allow the specific reviewed checkout:

```bash
git config --global --add safe.directory "$REPO_DIR"
```

Add other specific, trusted worktrees only as needed. To unmount:

```bash
fusermount3 -u "$HOME/sandbox-workspace"
```

A disconnected SSHFS mount does not mean files or Git history were deleted.
