# Homelab website

[All profiles](../README.md) · [Configuration](../profiles/homelab-website.yaml) · [Policy](../policies/homelab-website.yaml)

Use this sandbox to edit the Astro site, preview it on your laptop and run the browser and deployment tests locally.
It needs 2 CPUs and 4 GiB by default. No Cloudflare credentials are needed.

## Create and enter on the host

[Prepare the host](../README.md#prepare-the-host). Check that the dedicated [GitHub provider](github.md)
`homelab-website-github-rw` exists before creating the sandbox.

```bash
openshell provider list
./create-sandbox.sh --profile homelab-website --name dev --dry-run
```

Check the image tag, provider and `homelab-website-omp-data` volume. Only `.omp` survives replacement.
Save your changes outside the sandbox before removing it.

```bash
./create-sandbox.sh --profile homelab-website --name dev
```

Review the printed provider list and effective policy before entering. Expect website-only GitHub paths, OMP access,
npm downloads and audits, and read-only Sigstore metadata. Stop if the provider adds unrelated access.

```bash
export SANDBOX=openshell-homelab-website-dev
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
```

## Install inside the sandbox

```bash
cd /sandbox/Homelab-Website
test -w .omp && echo "OMP storage is writable"
git clone https://github.com/Nick-NetwrkDef/Homelab-Website.git project
cd project
git status --short --branch
npm ci
```

On later visits, go straight to `/sandbox/Homelab-Website/project`.
The image supplies Node.js 24.24.0, npm 11.21.3, GitHub CLI, Chromium and Gitleaks 8.30.1.
The project lockfile supplies Astro, TypeScript, Playwright, axe-core, Sharp and Wrangler.

## Preview the site

**Inside the sandbox**, start Astro on loopback.

```bash
npm run dev -- --host 127.0.0.1 --port 4321 --background
```

**In a second host terminal**, forward the sandbox port and verify the page responds.

```bash
export SANDBOX=openshell-homelab-website-dev
openshell forward start 4321 "$SANDBOX" -d
openshell forward list
curl --fail http://127.0.0.1:4321/
```

If the host is remote, run this on your **laptop** using your SSH alias or `user@host`. Leave the tunnel open.

```bash
read -r -p 'Development host: ' SSH_HOST
ssh -N -L 127.0.0.1:4321:127.0.0.1:4321 "$SSH_HOST"
```

Open [localhost:4321](http://127.0.0.1:4321/). Keep both listeners on loopback.
When finished, stop the tunnel with Ctrl+C, run `openshell forward stop 4321 "$SANDBOX"` on the host
and `npx astro dev stop` inside the sandbox.

## Run checks inside the sandbox

Run these in the project directory. Investigate each failure before continuing.

```bash
npm run check
npm run build
npm run verify:build
npm test
npm run test:browser
npm run test:deploy
npm audit --audit-level=high
npm audit signatures
gitleaks git --redact --no-banner
```

The ordinary build produces a nonproduction preview. `test:deploy` runs Wrangler locally.
The image disables Astro telemetry, Wrangler metrics and remote Cloudflare metadata fetching.
Keep publication separate. Before committing, scan staged changes with `gitleaks git --staged --redact --no-banner`.

**Browser troubleshooting.** The [image](../Dockerfile) installs Chromium Headless Shell revision 1255 and its Linux dependencies
for Playwright 1.65.2 under `PLAYWRIGHT_BROWSERS_PATH`. Update the image and profile check together when Playwright changes.
For browser, workerd or registry denials, [inspect the host logs](operations.md#find-and-inspect-a-sandbox) before changing policy.
