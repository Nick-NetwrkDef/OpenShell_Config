# Offline security-testing acceptance

The workload has no outbound allow rules, credentials supplied by providers,
host mounts or persistent volumes. It is an offline local toolkit, not a cloud
coding agent. The host image build downloads dependencies; load a reviewed
pre-built image if the host itself must be offline.

## Before creation (host)

Inspect the global gateway policy if supported by the installed CLI:

```bash
openshell policy get --global --full
```

Do not use this profile if a permissive global policy is active or the operator
cannot establish which policy applies. Do not change global policy simply to
create a sandbox; that could affect other workloads. Global policy can override a
sandbox's base policy; later provider attachments, policy updates and approved
network requests can also broaden access.

```bash
./create-sandbox.sh --profile security-testing --name local-lab --dry-run
./create-sandbox.sh --profile security-testing --name local-lab
```

The creation engine checks the JSON effective policy after creation and
withholds the entry command if its restrictive configuration cannot be verified.
On failure, do not enter or load any testing input; inspect the sandbox and
retire it or correct the policy first.

## Verify on the gateway

```bash
SANDBOX=security-test-local-lab
openshell sandbox get "$SANDBOX"
openshell sandbox provider list "$SANDBOX"
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
```

Confirm no providers, empty network allowlist, hard-requirement Landlock, and only
the intended writable paths. Confirm the policy revision is loaded. Inspect
Docker's mounts and process identity; ensure no host socket, secrets or host
directories are exposed.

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

Both curls must fail due to the network policy. Check denied-request logs from
the host and verify direct IP and private LAN egress are denied as well using
controlled, authorized test endpoints. A timeout alone is not evidence that
policy enforcement works. Do not approve denied requests in the terminal.

This profile relies on OpenShell and its gateway's network enforcement, and
permits sandbox-local communication and management access. It is not a
physical air gap or a replacement for a dedicated isolated VM or independent
network firewall. Verify live enforcement before loading any test input;
recheck after configuration changes. Offline tests alone cannot establish
runtime isolation.
