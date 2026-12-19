# OpenShell coding sandboxes

Create a Linux development sandbox with Docker and [NVIDIA OpenShell](https://docs.nvidia.com/openshell/latest/about/run-your-first-agent).
Choose a profile to set the tools, network access, credentials and storage.

| I want to… | Profile | What persists across replacements |
| --- | --- | --- |
| Try Oh My Pi (OMP), Node.js or Python without GitHub credentials | [`exploratory`](#create-your-first-sandbox) | Nothing |
| Develop NetworkWatch with PostgreSQL and the AWS CLI | [`networkwatch`](docs/networkwatch.md) | OMP and local application data |
| Preview the Astro site and run Chromium tests | [`homelab-website`](docs/homelab-website.md) | Website OMP data |
| Run local tests with outbound access blocked | [`security-testing`](docs/security-testing.md) | Nothing |

**New here?** Start with `exploratory`. Running `./create-sandbox.sh` without arguments selects NetworkWatch and prompts for a number.

## Prepare the host

Use a Linux host with Git, Python 3.9+, PyYAML, Docker Engine and a running OpenShell gateway.
Run setup as your normal user. On Ubuntu or Debian, install PyYAML with `sudo apt-get install python3-yaml` if needed.

```bash
git clone https://github.com/Nick-NetwrkDef/OpenShell_Config.git
cd OpenShell_Config
python3 -c 'import yaml'
docker version
openshell status
./create-sandbox.sh --list-profiles
```

Already cloned the repo? Run `git pull --ff-only` from the checkout and skip the clone.
If you chose a project or security-testing profile, follow its guide in the table above.

## Create your first sandbox

**On the host**, preview the commands. A dry run reads local configuration only.

```bash
./create-sandbox.sh --profile exploratory --name first --dry-run
```

Look for `explore-first`, 2 CPUs, 4 GiB of memory, no provider and no mounts.
Run the same command without `--dry-run` to build the image and start the sandbox.

```bash
./create-sandbox.sh --profile exploratory --name first
```

After setup succeeds, open a shell in `explore-first`.

```bash
openshell sandbox exec -n explore-first --tty -- /bin/bash -l
```

**Inside the sandbox**, check your workspace and tools.

```bash
cd /sandbox/workspace
pwd
node --version
python3 --version
omp --version
```

Run `omp` to start the agent. Model access requires a separate sign-in. Type `exit` in the shell to disconnect.
To reconnect, repeat the `sandbox exec` command. **Save your work outside the sandbox before deleting it.** None of the supplied profiles persist the project checkout.

## Next steps

- [Create a profile for your own project](docs/creating-profiles.md) or [set up GitHub access](docs/github.md).
- [Troubleshoot setup, update a policy or configure OMP](docs/operations.md).
- [Open the workspace in VS Code with SSHFS](docs/operations.md#edit-files-with-vs-code).

The [launcher](create-sandbox.sh) calls the [setup script](scripts/sandbox.py), which builds the [Dockerfile](Dockerfile) target selected by a [profile](profiles/) and applies its [policy](policies/).
Keep host sudo access, the Docker socket, production credentials, host databases and client data outside the sandbox.
