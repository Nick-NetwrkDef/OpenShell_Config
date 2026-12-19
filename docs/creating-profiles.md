# Creating project profiles

Setup reads trusted local YAML from `profiles/<name>.yaml`. Each profile references a complete native OpenShell policy; there is no module composition, implicit merge or inherited NetworkWatch access.

## New standalone project

Copy the exploratory profile (e.g. to `profiles/python-lab.yaml`):

- Match `name` to the filename stem; choose a unique `name_prefix`, image tag and workspace.
- For no GitHub access, retain `image.target: exploratory`, `offline: false` and `provider: null`.
- Copy `policies/exploratory.yaml` to a separate project policy and update its explicit workspace path.
- Set resources and optional volumes. Use new, project-specific Docker volume names and relative targets under the workspace (e.g. `.local` or `.omp`). Do not reuse another project's volumes or cover existing source or credentials.
- Setup creates missing volumes with attachable labels; verify admission, ownership and writable paths on the gateway.

The exploratory, development and homelab-website targets accept a workspace build argument. Use unique image tags so builds cannot replace another project's image. Export files and sessions before deleting a sandbox without named volumes; automatic workspace persistence and deletion commands are not implemented. Review all commands in a dry run before creation.

## Repository-backed project

Start with a standalone profile. Select `development` for the `GITHUB_TOKEN` credential helper, configure a dedicated least-privilege GitHub provider and add the intended repository's Git transport paths to its policy.

Use NetworkWatch's GitHub rules as a template, replacing repository paths. Never reuse the NetworkWatch provider or grant all-repository access. Review provider scope and effective policy separately. Setup attaches only the named provider; it does not create providers, generate GitHub permissions, infer credential scopes or clone repositories.

The [Homelab website profile](homelab-website.md) is a dedicated repository-backed
target with a different pinned Node toolchain and its own provider and policy.
Do not reuse its provider, volume, policy or image tag for other projects.

## Verification

```bash
python3 -m unittest discover -s tests -v
./create-sandbox.sh --list-profiles
./create-sandbox.sh --profile python-lab --name first --dry-run
```

Offline tests cover parsing and command construction, not image builds or enforcement. On the gateway:

- Verify NetworkWatch volume handoff, provider and PostgreSQL.
- Create an exploratory sandbox concurrently. Verify writable workspace, working agent CLIs, no NetworkWatch volumes/providers, GitHub blocked unless separately authorized, and intended APIs reachable.
- Check effective policy, expected Landlock mode, process identity and workdir.

The `security-testing` target requires `offline: true`, no provider or volumes, and the restricted policy. Profile overrides cannot make it connected. See [Security testing](security-testing.md).
