# Creating project profiles

The creation engine reads trusted local YAML profiles from `profiles/<name>.yaml`.
These are repository configuration files, not native OpenShell policy files.
The profile supplies a complete, separate native policy path. Policy module
composition is deliberately deferred; there is no implicit merge or inherited
NetworkWatch access.

## New standalone project

Copy the exploratory profile to a new name (e.g. `profiles/python-lab.yaml`).

- Set `name` to the filename stem.
- Choose a unique `name_prefix`, image tag and workspace.
- Keep `image.target: exploratory`, `offline: false` and `provider: null` for a project without GitHub.
- Copy `policies/exploratory.yaml` to a separate project policy and change its
  explicit workspace path to match the selected workspace.
- Set resources and optional volume mappings. Volume sources must be new,
  project-specific Docker names, never those of another project.
- Use relative mount paths beneath the workspace (e.g. `.local` or `.omp`).
  The setup engine creates missing volumes with the existing attachable labels;
  inspect admission, ownership and actual writable paths on your gateway.
  Avoid mounting a directory over existing source or credential configuration.
- Run a dry run and review every generated command before creating.

The generic targets accept a workspace build argument. Use a unique image tag per
custom workspace to prevent one project build from replacing another project's
image. With no named volumes, sandbox files and agent sessions must be exported
before deletion. There is no automatic workspace persistence or deletion command.

## Repository-backed project

Start from a standalone project profile, select the `development` image target
(which includes the GITHUB_TOKEN credential helper), configure a dedicated
least-privilege GitHub provider and explicitly add the intended repository's Git
transport paths to its policy. Use the exact NetworkWatch GitHub policy rules as
a template but replace their repository paths; never copy the NetworkWatch
provider or grant all-repository access. Provider scope and effective policy must
be reviewed independently. The setup engine attaches only the provider named in
the profile; it does not create providers, generate GitHub permissions, infer
credential scopes, or clone a repository.

## Verification

```bash
python3 -m unittest discover -s tests -v
./create-sandbox.sh --list-profiles
./create-sandbox.sh --profile python-lab --name first --dry-run
```

Offline tests validate profile parsing and command construction, not Docker
image builds or actual OpenShell enforcement. On the gateway, validate
NetworkWatch's existing volume handoff, provider and PostgreSQL, then create an
exploratory sandbox concurrently and verify its workspace is writable, agent
CLIs work, no NetworkWatch volumes/providers are attached, GitHub is blocked
unless separately authorized, and intended API calls succeed. Check the effective
policy and verify the expected Landlock mode, process identity and workdir.

The dedicated `security-testing` target requires `offline: true`, no provider or volumes, and the restricted policy. It cannot be converted to a connected sandbox through profile overrides. See [Security testing](security-testing.md).
