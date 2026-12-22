#!/usr/bin/env python3
"""Resolve trusted local profiles and create an OpenShell sandbox on its host."""
import argparse
import fcntl
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import subprocess
import sys

try:
    import yaml
except ImportError:
    sys.exit("PyYAML is required on the host (Ubuntu/Debian: sudo apt-get install python3-yaml).")

ROOT = Path(__file__).resolve().parents[1]
# OpenShell reserves space for workspace and service names in routed hostnames.
MAX_SANDBOX_NAME_LENGTH = 19
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\Z")
NUMBER = re.compile(r"[1-9][0-9]*\Z")
MEMORY = re.compile(r"[1-9][0-9]*(?:Mi|Gi)\Z")
TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*\Z")
IMAGE = re.compile(r"[a-z0-9][a-z0-9_.-]*:[a-zA-Z0-9][a-zA-Z0-9_.-]*\Z")


class ConfigError(ValueError):
    pass


class UniqueLoader(yaml.SafeLoader):
    """Do not silently accept duplicate YAML keys."""


def unique_mapping(loader, node):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if not isinstance(key, str) or key in mapping:
            raise ConfigError(f"Invalid or duplicate YAML key: {key!r}")
        mapping[key] = loader.construct_object(value_node)
    return mapping


UniqueLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping
)


def read_yaml(path):
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Cannot load {path}: {exc}") from exc


def keys(value, expected, label):
    if not isinstance(value, dict) or set(value) != set(expected.split()):
        raise ConfigError(f"{label} must contain exactly: {expected}")


def match(value, pattern, label):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ConfigError(f"Invalid {label}: {value!r}")
    return value


def child_path(value, label):
    if not isinstance(value, str) or not value:
        raise ConfigError(f"Invalid {label}")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or str(path) != value or value == ".":
        raise ConfigError(f"Invalid relative {label}: {value!r}")
    return path


def positive_int(value, label):
    if type(value) is not int or value < 1:
        raise ConfigError(f"{label} must be a positive integer")
    return value


def validate_offline_policy(policy, workspace):
    """Reject a permissive or unrecognized effective policy for offline workloads."""
    if not isinstance(policy, dict) or type(policy.get("version")) is not int or policy["version"] != 1:
        raise ConfigError("Offline policy must be valid version 1 data")
    if policy.get("network_policies", {}) != {}:
        raise ConfigError("Offline sandbox must have no network policies")
    if policy.get("network_middlewares", {}) not in ({}, None):
        raise ConfigError("Offline sandbox must have no network middleware")
    if policy.get("landlock", {}).get("compatibility") != "hard_requirement":
        raise ConfigError("Offline sandbox requires hard-requirement Landlock")
    filesystem = policy.get("filesystem_policy")
    allowed_read_only = {"/bin", "/usr", "/lib", "/etc", "/proc", "/dev/urandom"}
    allowed_write = {workspace, "/tmp", "/dev/null"}
    if (not isinstance(filesystem, dict)
            or filesystem.get("include_workdir") is not False
            or not isinstance(filesystem.get("read_only"), list)
            or not isinstance(filesystem.get("read_write"), list)
            or set(filesystem["read_only"]) != allowed_read_only
            or set(filesystem["read_write"]) != allowed_write):
        raise ConfigError("Offline sandbox filesystem policy does not match the restricted allowlist")


def load_profile(name, root=ROOT):
    match(name, SLUG, "profile name")
    profile = read_yaml(root / "profiles" / f"{name}.yaml")
    keys(profile, "version name name_prefix naming image workspace resources policy provider offline volumes", "profile")
    if type(profile["version"]) is not int or profile["version"] != 1 or profile["name"] != name:
        raise ConfigError("Profile version/name mismatch")
    match(profile["name_prefix"], SLUG, "name prefix")
    if profile["naming"] not in ("name", "number"):
        raise ConfigError("naming must be name or number")
    keys(profile["image"], "tag target checks", "image")
    match(profile["image"]["tag"], IMAGE, "local image tag")
    match(profile["image"]["target"], TOKEN, "Docker build target")
    checks = profile["image"]["checks"]
    if not isinstance(checks, list) or not checks or any(
        not isinstance(check, str) or not shlex.split(check) for check in checks
    ):
        raise ConfigError("image checks must be a nonempty list of commands")
    workspace = profile["workspace"]
    if not isinstance(workspace, str) or not re.fullmatch(r"/sandbox/[a-zA-Z0-9][a-zA-Z0-9_.-]*", workspace):
        raise ConfigError("workspace must be a single project directory under /sandbox")
    if profile["image"]["target"] == "networkwatch" and workspace != "/sandbox/NetworkWatch":
        raise ConfigError("The legacy NetworkWatch target requires /sandbox/NetworkWatch")
    keys(profile["resources"], "cpu memory", "resources")
    positive_int(profile["resources"]["cpu"], "CPU")
    match(profile["resources"]["memory"], MEMORY, "memory")
    policy = (root / child_path(profile["policy"], "policy path")).resolve()
    if not policy.is_relative_to(root.resolve()) or not policy.is_file():
        raise ConfigError("Policy must be a file inside the repository")
    policy_data = read_yaml(policy)
    if not isinstance(policy_data, dict) or type(policy_data.get("version")) is not int or policy_data["version"] != 1:
        raise ConfigError("Expected a version 1 OpenShell policy")
    if profile["provider"] is not None:
        match(profile["provider"], TOKEN, "provider")
    if profile["image"]["target"] == "exploratory" and profile["provider"] is not None:
        raise ConfigError("Select the development target for repository-backed projects")
    volumes = profile["volumes"]
    if not isinstance(volumes, list):
        raise ConfigError("volumes must be a list")
    sources, targets = set(), set()
    for volume in volumes:
        keys(volume, "source target", "volume")
        source = match(volume["source"], TOKEN, "volume source")
        target = child_path(volume["target"], "volume target")
        if source in sources or any(
            target == existing or target in existing.parents or existing in target.parents
            for existing in targets
        ):
            raise ConfigError("Duplicate source or overlapping volume targets")
        sources.add(source)
        targets.add(target)
    if type(profile["offline"]) is not bool:
        raise ConfigError("offline must be a boolean")
    if profile["offline"] != (profile["image"]["target"] == "security-testing"):
        raise ConfigError("The security-testing image requires offline mode and vice versa")
    if profile["offline"]:
        if workspace != "/sandbox/security-testing" or profile["provider"] is not None or volumes:
            raise ConfigError("Offline sandbox requires its dedicated workspace, no provider, and no volumes")
        validate_offline_policy(policy_data, workspace)
    return profile


def resolve(profile, *, number=None, name=None, cpu=None, memory=None, root=ROOT):
    if profile["naming"] == "number":
        if name is not None:
            raise ConfigError("This profile uses --number, not --name")
        if number is None:
            number = input("New sandbox number (e.g. 9): ")
        suffix = match(number, NUMBER, "sandbox number")
    else:
        if number is not None:
            raise ConfigError("This profile uses --name, not --number")
        if name is None:
            name = input("New sandbox name: ")
        suffix = match(name, SLUG, "sandbox name")
    sandbox = f'{profile["name_prefix"]}-{suffix}'
    if len(sandbox) > MAX_SANDBOX_NAME_LENGTH:
        raise ConfigError(f"Sandbox name must be at most {MAX_SANDBOX_NAME_LENGTH} characters (including prefix)")
    cpu = positive_int(cpu if cpu is not None else profile["resources"]["cpu"], "CPU")
    memory = match(memory if memory is not None else profile["resources"]["memory"], MEMORY, "memory")
    workspace = profile["workspace"]
    mounts = [
        {"type": "volume", "source": volume["source"],
         "target": f'{workspace}/{volume["target"]}', "read_only": False}
        for volume in profile["volumes"]
    ]
    image = profile["image"]["tag"]
    target = profile["image"]["target"]
    build = ["docker", "build", "--pull", "--target", target, "-t", image]
    if target in ("exploratory", "development", "homelab-website"):
        build += ["--build-arg", f"SANDBOX_WORKSPACE={workspace}"]
    build.append(str(root))
    verification = " && ".join(shlex.join(shlex.split(check)) for check in profile["image"]["checks"])
    check = ["docker", "run", "--rm", "--entrypoint", "/bin/bash", image, "-c", verification]
    create = [
        "openshell", "sandbox", "create", "--name", sandbox, "--from", image,
        "--cpu", str(cpu), "--memory", memory,
        "--policy", str(root / profile["policy"]),
        "--env", f"XDG_DATA_HOME={workspace}/.local/share",
        "--env", f"XDG_STATE_HOME={workspace}/.local/state",
        "--env", f"XDG_CONFIG_HOME={workspace}/.config",
    ]
    if mounts:
        create += ["--driver-config-json", json.dumps({"docker": {"mounts": mounts}})]
    create += ["--detach", "--", "sleep", "infinity"]
    return {
        "profile": profile["name"], "sandbox": sandbox, "workspace": workspace,
        "offline": profile["offline"],
        "provider": profile["provider"], "mounts": mounts, "build": build,
        "check": check, "create": create,
    }


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def exists(args):
    return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def check_volumes_idle(mounts):
    for mount in mounts:
        source = mount["source"]
        containers = run(
            ["docker", "ps", "--filter", f"volume={source}", "--format", "{{.Names}}"],
            stdout=subprocess.PIPE, text=True,
        ).stdout.strip()
        if containers:
            raise ConfigError(f"{source} is in use by {containers}. Stop its owner before reusing it.")


def verify_offline_effective_policy(plan):
    """Do not hand off an offline sandbox whose effective policy cannot be verified."""
    result = run(["openshell", "policy", "get", plan["sandbox"], "--full", "--output", "json"],
                 stdout=subprocess.PIPE, text=True)
    try:
        policy = json.loads(result.stdout)["policy"]
        validate_offline_policy(policy, plan["workspace"])
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ConfigError("Offline effective policy verification failed: do not enter the sandbox; inspect gateway policy and retire or correct it.") from exc


def execute(plan):
    sandbox, provider, mounts = plan["sandbox"], plan["provider"], plan["mounts"]
    # Keep the legacy lock name so old and new setup processes serialize volume
    # handoffs for the same operator; never delete volumes or existing sandboxes.
    lock_path = Path(os.environ.get("XDG_RUNTIME_DIR") or Path.home()) / "openshell-kilo-setup.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ConfigError("Another sandbox setup is running.") from exc
        print(f"\nStep 1. Checking the host for {sandbox}", flush=True)
        for command in (["docker", "version"], ["openshell", "--version"],
                        ["openshell", "status"], ["openshell", "sandbox", "list"]):
            run(command)
        if provider:
            run(["openshell", "provider", "list"])
            run(["openshell", "provider", "get", provider], stdout=subprocess.DEVNULL)
        if exists(["openshell", "sandbox", "get", sandbox]):
            raise ConfigError(f"{sandbox} already exists. Choose a different name.")
        check_volumes_idle(mounts)
        print("\nStep 2. Building and checking the image", flush=True)
        run(plan["build"])
        run(plan["check"])
        print(f"\nStep 3. Creating {sandbox}", flush=True)
        check_volumes_idle(mounts)
        for mount in mounts:
            source = mount["source"]
            if not exists(["docker", "volume", "inspect", source]):
                run(["docker", "volume", "create",
                     "--label", "openshell.ai/sandbox-attachable=true",
                     "--label", "openshell.ai/sandbox-attachable-workspace=default", source])
        run(plan["create"])
        print(f"{sandbox} was created. If a remaining check fails, inspect it; do not recreate blindly.", flush=True)
        run(["openshell", "sandbox", "get", sandbox])
        run(["openshell", "sandbox", "list"])
        if provider:
            print(f"\nStep 4. Attaching {provider}", flush=True)
            run(["openshell", "sandbox", "provider", "attach", sandbox, provider, "--wait"])
        else:
            print("\nStep 4. No provider configured; skipping attachment.", flush=True)
        run(["openshell", "sandbox", "provider", "list", sandbox])
        run(["openshell", "policy", "list", sandbox])
        run(["openshell", "policy", "get", sandbox, "--full"])
        if plan["offline"]:
            verify_offline_effective_policy(plan)
            print("Offline effective policy verified; do not approve network requests or attach providers.", flush=True)
    print("\nSteps 1–4 complete. Run these commands on the host when ready for step 5:")
    print(f"export SANDBOX={sandbox}")
    print('openshell sandbox exec -n "$SANDBOX" --tty -- /bin/bash -l')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="networkwatch")
    parser.add_argument("--list-profiles", action="store_true")
    parser.add_argument("--number")
    parser.add_argument("--name")
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--memory")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        if args.list_profiles:
            for path in sorted((ROOT / "profiles").glob("*.yaml")):
                print(path.stem)
            return 0
        plan = resolve(load_profile(args.profile), number=args.number, name=args.name,
                       cpu=args.cpu, memory=args.memory)
        if args.dry_run:
            print(json.dumps(plan, indent=2))
        else:
            execute(plan)
        return 0
    except (ConfigError, EOFError, OSError, subprocess.CalledProcessError, ValueError) as exc:
        print(f"Sandbox setup failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
