# GitHub access

[All profiles](../README.md) · [NetworkWatch](networkwatch.md) · [Homelab website](homelab-website.md)

Only the two project profiles need GitHub access. Run these commands on the **host** in the same OpenShell workspace you use for setup.

| Project | Provider name expected by setup | Repository |
| --- | --- | --- |
| [NetworkWatch](../profiles/networkwatch.yaml) | `networkwatch-github-rw` | `Nick-NetwrkDef/NetworkWatch` |
| [Homelab website](../profiles/homelab-website.yaml) | `homelab-website-github-rw` | `Nick-NetwrkDef/Homelab-Website` |

```bash
openshell provider list
```

If the intended provider already exists with the right scope, return to your project guide. Setup attaches it automatically.

## Set up a new provider

An OpenShell **provider profile** defines which tools and endpoints can use a credential.
A **provider** stores the credential. The YAML under [profiles/](../profiles/) selects a sandbox configuration and names the provider to attach.

1. Create a [fine-grained GitHub token](https://github.com/settings/personal-access-tokens/new) for just your project. Grant Contents read access for cloning, write access for pushes and Pull requests write access only if you need to manage PRs. Keep other optional permissions off.
2. Run `openshell profile list` and inspect the intended type with `openshell profile describe TYPE_ID -o yaml`. Check for `GITHUB_TOKEN`, Git HTTPS at `github.com` and the appropriate Git binary. A REST-only provider cannot clone. For website API access, also check `api.github.com` and `/usr/bin/gh`.
3. If no suitable type exists, follow [OpenShell's provider guide](https://docs.nvidia.com/openshell/latest/how-it-works/providers/overview) to import a dedicated profile into your workspace. Use a unique ID and restrict Git paths to the project, following the [NetworkWatch](../policies/networkwatch.yaml) or [website](../policies/homelab-website.yaml) policy. Leave shared profiles unchanged.

In Bash, enter the exact provider name from the table and the imported type ID. Paste the token only at the hidden prompt.

```bash
(
  set +x
  read -r -p 'Provider name: ' PROVIDER
  read -r -p 'Provider type ID: ' TYPE_ID
  read -rs -p 'GitHub token: ' GITHUB_TOKEN
  printf '\n'
  test -n "$GITHUB_TOKEN" || exit 1
  export GITHUB_TOKEN
  openshell provider create --name "$PROVIDER" --type "$TYPE_ID" --credential GITHUB_TOKEN
)
openshell provider list
```

The subshell keeps the token out of the command line and your parent shell. Never paste it into a clone URL, repository file or log.

## Recover a failed attachment

If creation succeeded but attachment failed, check the provider and sandbox names before attaching. Skip this step if the intended provider is already listed.

```bash
openshell sandbox list
read -r -p 'Sandbox name: ' SANDBOX
openshell sandbox provider list "$SANDBOX"
```

```bash
read -r -p 'Provider name: ' PROVIDER
openshell sandbox provider attach "$SANDBOX" "$PROVIDER" --wait
openshell sandbox provider list "$SANDBOX"
openshell policy get "$SANDBOX" --full
```

Providers can add network permissions. Verify the effective policy against the project, then open a fresh sandbox shell to pick up the credential.
If cloning still fails, check token scope, expiration, the exact HTTPS URL and the [Git helper](operations.md#git-authentication).
