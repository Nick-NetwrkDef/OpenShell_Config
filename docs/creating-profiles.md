# Create a project profile

[All profiles](../README.md) · [Example profile](../profiles/exploratory.yaml) · [Example policy](../policies/exploratory.yaml)

A **profile** selects an image, workspace, resources, provider and volumes. Its **policy** sets the sandbox's filesystem and network permissions.
Each profile points to one complete policy. Setup runs the image checks you specify, so review configuration from other sources before using it.

## Start with a standalone project

[Prepare the host](../README.md#prepare-the-host), then copy the exploratory files from the repo root.
Choose another name if either file already exists.

```bash
cp -i profiles/exploratory.yaml profiles/python-lab.yaml
cp -i policies/exploratory.yaml policies/python-lab.yaml
```

Edit these fields in `profiles/python-lab.yaml`. Keep the remaining fields, including the image checks.

| Field | Example value | Why |
| --- | --- | --- |
| `name` | `python-lab` | Must match the filename without `.yaml`. |
| `name_prefix` | `python-lab` | With `--name first`, creates `python-lab-first`. The full name, including the hyphen and suffix, must be at most 19 characters. |
| `image.tag` | `openshell-python-lab:dev` | Prevents overwriting another project's image. |
| `workspace` | `/sandbox/python-lab` | Sets the working directory and cache paths. |
| `policy` | `policies/python-lab.yaml` | Selects your own copy of the policy. |

In `policies/python-lab.yaml`, replace `/sandbox/workspace/.omp` with `/sandbox/python-lab/.omp`.
Keep `image.target: exploratory`, `provider: null` and `offline: false` for a connected sandbox without GitHub.

## Check the result

```bash
python3 -m unittest discover -s tests -v
./create-sandbox.sh --list-profiles
./create-sandbox.sh --profile python-lab --name first --dry-run
```

Review the image tag, policy, workspace and mounts. To create the sandbox with a one-time resource override, run:

```bash
./create-sandbox.sh --profile python-lab --name first --cpu 4 --memory 8Gi
```

Use the printed entry command. Check `id`, `pwd` and `omp --version` inside.
On the host, [inspect the effective policy and providers](operations.md#find-and-inspect-a-sandbox).
A dry run checks the planned commands. Only the running gateway can demonstrate enforcement.

## Add only what the project needs

- **Private repository.** Select the `development` target for the Git credential helper. Add a [dedicated provider](github.md) and copy only the relevant Git transport rules from the [NetworkWatch policy](../policies/networkwatch.yaml), replacing its repository paths. Setup attaches the provider. Clone the project yourself inside the sandbox.
- **Persistent data.** Use unique Docker volume names with relative targets such as `.omp`. Avoid covering source files or sharing credentials across projects. Setup creates missing volumes with attachment labels. Check gateway admission and verify the agent can write to each mount.
- **Different tools.** See the [website example](homelab-website.md). The [setup script](../scripts/sandbox.py) passes `SANDBOX_WORKSPACE` to the exploratory, development and homelab-website targets.
- **Offline testing.** Follow the [security-testing guide](security-testing.md). This target requires its restricted policy, `offline: true`, no provider and no volumes.
