# NetworkWatch

[All profiles](../README.md) · [Configuration](../profiles/networkwatch.yaml) · [Policy](../policies/networkwatch.yaml)

This is the default profile. It includes OMP, Node.js 22, Python, the AWS CLI and PostgreSQL 18.7.
The default allocation is 3 CPUs and 6 GiB.

## Create and enter on the host

[Prepare the host](../README.md#prepare-the-host) and check that the [GitHub provider](github.md)
`networkwatch-github-rw` exists in your OpenShell workspace. Use an unused sandbox number. New sandboxes use the shorter `networkwatch-<number>` name to fit OpenShell's 19-character limit. Existing sandboxes keep their original names.

```bash
openshell sandbox list
./create-sandbox.sh --profile networkwatch --number 10 --dry-run
```

Review the two mounts. `networkwatch-omp-data` holds `.omp` and `networkwatch-kilo-data` is the legacy name for `.local`.
Only one running sandbox can use them at a time. If setup reports a busy volume, save your work and stop its owner before retrying.

```bash
./create-sandbox.sh --profile networkwatch --number 10
```

Setup builds and checks `openshell-networkwatch:dev`, starts the sandbox and attaches the provider.
Check that the provider and GitHub paths in the printed policy match NetworkWatch. If attachment fails, [resume at that step](github.md#recover-a-failed-attachment).

```bash
export SANDBOX=networkwatch-10
openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l
```

## Clone inside the sandbox

Check that both mounts are writable. Clone into the `NetworkWatch` subdirectory so the repository stays separate from agent data.

```bash
cd /sandbox/NetworkWatch
id
test -w .omp && test -w .local && echo "Both mounts are writable"
git clone https://github.com/Nick-NetwrkDef/NetworkWatch.git NetworkWatch &&
  cd NetworkWatch && git status --short --branch
```

On later visits, go straight to `/sandbox/NetworkWatch/NetworkWatch` and run `omp`.
The image configures Git's credential helper in system configuration so it works even if the gateway changes `HOME` from `/home/agent`. [Check where OMP writes sessions](operations.md#check-omp-storage) before relying on persistence.

## Optional local PostgreSQL database

The image installs the server and client packages from the [PostgreSQL Ubuntu repository](https://www.postgresql.org/download/linux/ubuntu/).
It verifies the signing key and disables automatic cluster creation. Use the following once as `agent` for an empty, disposable cluster with synthetic data.

```bash
command -v initdb
command -v pg_ctl
postgres --version

umask 077
export PGDATA=/tmp/project-pgdata

initdb -D "$PGDATA" \
  --username=agent \
  --encoding=UTF8 \
  --locale=C \
  --auth-local=peer \
  --auth-host=scram-sha-256

pg_ctl -D "$PGDATA" \
  -l "$PGDATA/server.log" \
  -o "-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp -c dynamic_shared_memory_type=mmap" \
  -w start

psql -h /tmp -U agent -d postgres \
  -c "CREATE DATABASE project_dev;"

psql -h /tmp -U agent -d project_dev \
  -c "SELECT current_user, current_database(), version();"
```

To stop it in the same shell, run `pg_ctl -D "$PGDATA" -w stop`.
If you reconnect, set `export PGDATA=/tmp/project-pgdata` and use the start command above for an existing cluster.
The database lives under `/tmp` and is disposable.
