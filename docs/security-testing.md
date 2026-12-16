# Offline security-testing acceptance

Local tools only: no outbound allow rules, provider credentials, host mounts or persistent volumes. Host image builds download dependencies; use a reviewed pre-built image if the host must be offline.

## Before creation (host)

Inspect global policy if the installed CLI supports it:

```bash
openshell policy get --global --full
```

Do not proceed if the global policy is permissive or unknown. Changing it can affect other workloads. Global policy can override sandbox base policy; later providers, policy updates and approved requests can broaden access.

```bash
./create-sandbox.sh --profile security-testing --name local-lab --dry-run
./create-sandbox.sh --profile security-testing --name local-lab
```

Setup checks the JSON effective policy and withholds entry commands if verification fails. On failure, do not enter or load inputs; inspect and retire the sandbox or correct its policy first.

## Verify on the gateway

```bash
SANDBOX=security-test-local-lab
openshell sandbox get "$SANDBOX"
openshell sandbox provider list "$SANDBOX"
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
```

Confirm the loaded revision has no providers, an empty network allowlist, hard-requirement Landlock and only intended writable paths. Inspect Docker mounts and process identity; verify no host socket, secrets or host directories are exposed.

## Inside the sandbox (benign negative tests)

```bash
id
pwd
touch /sandbox/security-testing/write-test
test ! -w /etc
command -v omp && echo "UNEXPECTED: OMP installed"
curl --connect-timeout 5 --max-time 10 https://example.com
curl --connect-timeout 5 --max-time 10 https://api.anthropic.com
```

Both curls must fail due to policy. Check host denial logs and test direct IP/private LAN egress with controlled, authorized endpoints. A timeout alone does not prove enforcement. Never approve denied requests.

OpenShell and the gateway enforce network access while allowing sandbox-local communication and management access. This is not a physical air gap or a substitute for a dedicated isolated VM or independent firewall. Offline tests cannot establish runtime isolation; verify live enforcement before loading test inputs and after configuration changes.
