# Offline security testing

[All profiles](../README.md) · [Configuration](../profiles/security-testing.yaml) · [Policy](../policies/security-testing.yaml)

Use this profile for authorized local tests with Python, Node.js, Git, compiler tools, OpenSSL, jq, file and binutils.
It omits OMP and blocks outbound workload traffic. Host builds still download packages. For hostile malware analysis, use disposable infrastructure with independent network enforcement.

## Check isolation on the host

[Prepare the host](../README.md#prepare-the-host) and inspect the global policy if the installed CLI supports it.

```bash
openshell policy get --global --full
```

Do not proceed if the global policy is permissive or unknown. Changing it can affect other workloads. Global policy can override the sandbox policy. Never attach providers or approve network requests for this profile.

```bash
./create-sandbox.sh --profile security-testing --name local-lab --dry-run
```

Confirm that the plan has no provider or mounts and uses the security-testing policy. Then create the sandbox.

```bash
./create-sandbox.sh --profile security-testing --name local-lab
```

Setup checks the JSON effective policy and withholds entry commands if verification fails. On failure, do not enter or load inputs. Inspect and retire the sandbox or correct its policy first.

## Verify on the gateway

```bash
SANDBOX=security-test-local-lab
openshell sandbox get "$SANDBOX"
openshell sandbox provider list "$SANDBOX"
openshell policy list "$SANDBOX"
openshell policy get "$SANDBOX" --full
```

Confirm the loaded revision has no providers, an empty network allowlist, hard-requirement Landlock and only intended writable paths. Inspect Docker mounts and process identity. Verify no host socket, secrets or host directories are exposed.

Once those checks pass, enter the sandbox from the host.

```bash
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
```

## Test with harmless inputs inside the sandbox

```bash
id
pwd
touch /sandbox/security-testing/write-test
test ! -w /etc
command -v omp && echo "UNEXPECTED: OMP installed"
curl --connect-timeout 5 --max-time 10 https://example.com
curl --connect-timeout 5 --max-time 10 https://api.anthropic.com
```

Both curls must fail due to policy. Check denial logs with `openshell logs "$SANDBOX"` on the host and test direct IP/private LAN egress with controlled, authorized endpoints. A timeout alone does not prove enforcement. Never approve denied requests.

OpenShell and the gateway enforce network access while allowing sandbox-local communication and management access. This is not a physical air gap or a substitute for a dedicated isolated VM or independent firewall. Verify live enforcement before loading test inputs and after configuration changes.
