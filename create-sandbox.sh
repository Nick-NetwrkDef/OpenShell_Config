#!/usr/bin/env bash
# Host entry point; no-argument invocation retains the NetworkWatch workflow.
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec python3 "$repo_dir/scripts/sandbox.py" "$@"
