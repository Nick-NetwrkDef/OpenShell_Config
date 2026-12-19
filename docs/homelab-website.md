# Homelab website sandbox

## Toolchain and isolation

The website is an Astro static site. The `homelab-website` target uses Ubuntu
24.04 and the shared development tools, but its own Node.js **24.24.0** and npm
**11.21.3** from the pinned official Node image. It includes OMP, Git, GitHub
CLI, Chromium Headless Shell for Playwright **1.65.2** (revision 1255), and
Gitleaks **8.30.1**. The Gitleaks build verifies the Go module checksum; Go
is not installed in the final image. Chromium and its OS dependencies are
installed during the host-side image build. A pinned browser is readable
from `PLAYWRIGHT_BROWSERS_PATH` under `/usr/local/share`; update the image
pin and verification when the project's Playwright version changes.

NetworkWatch, exploratory and security-testing retain their Node.js 22
toolchains and existing policies. No PostgreSQL, AWS CLI, Docker socket,
Cloudflare credentials or deployment access are needed for the website.

## 1. Prepare and create (host)

Set up a dedicated OpenShell GitHub provider named
`homelab-website-github-rw` using the gateway's supported provider setup.
Restrict the credential to the Homelab-Website repository with only the
contents and pull request permissions needed. Do not reuse the NetworkWatch
provider or attach unrelated providers. The creation script does not provision
credentials or grant repository access.

~~~bash
openshell provider list
./create-sandbox.sh --profile homelab-website --name dev --dry-run
./create-sandbox.sh --profile homelab-website --name dev
~~~

The default allocation is 2 CPUs and 4 GiB. The sandbox is
`openshell-homelab-website-dev`. Verify the provider and effective policy
before entering:

~~~bash
export SANDBOX=openshell-homelab-website-dev
openshell sandbox provider list "$SANDBOX"
openshell policy get "$SANDBOX" --full
~~~

The base policy requires Landlock, permits writes to the dedicated workspace
and temporary files, and allows repository-scoped Git transport and REST API
access. It allows registry downloads and only the two npm advisory POST
paths; Sigstore trust metadata is read-only. It has the existing OMP
authentication, inference and version-discovery rules. There is no general
external-link, Cloudflare or Python-package access. Providers may contribute
additional permissions: inspect the effective policy and stop if it exceeds
the intended scope.

Only `.omp` persists in the project-specific named volume
`homelab-website-omp-data`; export or commit source before removing the
sandbox. The creation script guards against concurrent use of that volume.

## 2. Initialize and validate (sandbox)

~~~bash
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
~~~

Inside the sandbox:

~~~bash
cd /sandbox/Homelab-Website
id
node --version
npm --version
test -w .omp
git clone https://github.com/Nick-NetwrkDef/Homelab-Website.git project
cd project
git status --short --branch
npm ci
npm run check
npm run build
npm run verify:build
npm test
npm run test:browser
npm run test:deploy
npm audit --audit-level=high
npm audit signatures
gitleaks git --redact --no-banner
~~~

The project lockfile supplies Astro, TypeScript, Playwright, axe-core, Sharp
and Wrangler. The image's browser matches the pinned Playwright release; no
in-sandbox browser or apt install is needed. Wrangler's tests use the local
runtime and the image disables Astro telemetry, Wrangler metrics and remote
Cloudflare metadata fetching. Do not run Cloudflare login or deploy commands.
The ordinary build is nonproduction; release preflight and publication are
separate owner-controlled steps.

Before committing, run `gitleaks git --staged --redact --no-banner`. Inspect
the real exit codes for all checks. Do not disable security checks, weaken
Landlock, or widen egress to make a test pass. Inspect host-side OpenShell logs
if Chromium, workerd, npm auditing, or signature verification is denied.

## 3. View locally

Inside the sandbox:

~~~bash
npm run dev -- --host 127.0.0.1 --port 4321 --background
~~~

On the gateway host, verify the listener and forward it (check the installed
CLI's `openshell forward start --help` if needed):

~~~bash
openshell forward start 4321 "$SANDBOX" -d
openshell forward list
curl --fail http://127.0.0.1:4321/
~~~

If accessing the remote host from a laptop, SSH-forward port 4321 to the
host's loopback using your configured SSH hostname and user, then open
`http://localhost:4321/` locally. Do not bind the preview or forwarding to
a public interface. Stop the preview with `npx astro dev stop` in the sandbox
and stop forwarding on the host with `openshell forward stop 4321 "$SANDBOX"`.

## Verification

Host-side `python3 -m unittest discover -s tests -v` and dry runs check
configuration and isolation. The creation script also checks the image as
the non-root agent, including exact Node/npm versions and browser
availability. The actual build, gateway policy and provider, full website
test suite and port forwarding must be verified on the intended workstation.
