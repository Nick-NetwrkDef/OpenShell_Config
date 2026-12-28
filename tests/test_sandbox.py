import contextlib
import copy
import io
import json
import os
import shlex
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sandbox


class SandboxTests(unittest.TestCase):
    def test_networkwatch_compatibility(self):
        plan = sandbox.resolve(sandbox.load_profile("networkwatch"), number="10")
        self.assertEqual(plan["sandbox"], "networkwatch-10")
        self.assertEqual(plan["provider"], "networkwatch-github-rw")
        self.assertEqual(plan["build"][4:7], ["networkwatch", "-t", "openshell-networkwatch:dev"])
        self.assertIn("postgres --version", plan["check"][-1])
        self.assertIn("git config --system --get credential.https://github.com/Nick-NetwrkDef/NetworkWatch.git.helper",
                      plan["check"][-1])
        self.assertEqual(plan["create"], [
            "openshell", "sandbox", "create", "--name", "networkwatch-10",
            "--from", "openshell-networkwatch:dev", "--cpu", "3", "--memory", "6Gi",
            "--policy", str(sandbox.ROOT / "policies/networkwatch.yaml"),
            "--env", "XDG_DATA_HOME=/sandbox/NetworkWatch/.local/share",
            "--env", "XDG_STATE_HOME=/sandbox/NetworkWatch/.local/state",
            "--env", "XDG_CONFIG_HOME=/sandbox/NetworkWatch/.config",
            "--driver-config-json", json.dumps({"docker": {"mounts": [
                {"type": "volume", "source": "networkwatch-kilo-data", "target": "/sandbox/NetworkWatch/.local", "read_only": False},
                {"type": "volume", "source": "networkwatch-omp-data", "target": "/sandbox/NetworkWatch/.omp", "read_only": False},
            ]}}), "--detach", "--", "sleep", "infinity",
        ])

    def test_networkwatch_npm_verification_is_scoped(self):
        policy = sandbox.read_yaml(sandbox.ROOT / "policies/networkwatch.yaml")
        network = policy["network_policies"]
        for key in ("npm_registry", "npm_signature_trust"):
            self.assertEqual(network[key]["binaries"], [{"path": "/usr/bin/node"}])
        self.assertEqual(network["npm_registry"]["endpoints"], [{
            "host": "registry.npmjs.org", "port": 443, "protocol": "rest", "enforcement": "enforce",
            "rules": [
                {"allow": {"method": "GET", "path": "/**"}},
                {"allow": {"method": "HEAD", "path": "/**"}},
                {"allow": {"method": "OPTIONS", "path": "/**"}},
                {"allow": {"method": "POST", "path": "/-/npm/v1/security/advisories/bulk"}},
            ],
        }])
        self.assertEqual(network["npm_signature_trust"]["endpoints"], [{
            "host": "tuf-repo-cdn.sigstore.dev", "port": 443, "protocol": "rest",
            "enforcement": "enforce", "access": "read-only",
        }])

    def test_networkwatch_git_helper_survives_home_change(self):
        url = "https://github.com/Nick-NetwrkDef/NetworkWatch.git"
        dockerfile = (sandbox.ROOT / "Dockerfile").read_text()
        stage = dockerfile.split("FROM agent-tooling AS networkwatch\n", 1)[1]
        logical_lines = stage.replace('\\\n', " ").splitlines()
        command = next(line for line in logical_lines if line.startswith("RUN git config --system "))
        self.assertLess(stage.index("RUN git config --system"), stage.index("USER agent"))
        self.assertNotIn("git config --global", stage)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_home, runtime_home = root / "build-home", root / "runtime-home"
            build_home.mkdir()
            runtime_home.mkdir()
            env = {
                "PATH": os.environ["PATH"],
                "HOME": str(build_home),
                "XDG_CONFIG_HOME": str(build_home / ".config"),
                "GIT_CONFIG_SYSTEM": str(root / "gitconfig"),
                "GIT_TERMINAL_PROMPT": "0",
                "LANG": "C",
            }
            subprocess.run(shlex.split(command)[1:], env=env, cwd=root, check=True)
            env.update(HOME=str(runtime_home), XDG_CONFIG_HOME=str(runtime_home / ".config"),
                       GITHUB_TOKEN="synthetic-test-placeholder")

            def fill(target, current_env):
                return subprocess.run(["git", "credential", "fill"],
                                      input=f"url={target}\n\n", text=True,
                                      env=current_env, cwd=root, capture_output=True)

            result = fill(url, env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("username=x-access-token", result.stdout)
            self.assertIn("password=synthetic-test-placeholder", result.stdout)
            self.assertNotIn("synthetic-test-placeholder", (root / "gitconfig").read_text())
            for other_url in ("https://github.com/Nick-NetwrkDef/Homelab-Website.git",
                              "https://example.com/Nick-NetwrkDef/NetworkWatch.git"):
                with self.subTest(url=other_url):
                    result = fill(other_url, env)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertNotIn("synthetic-test-placeholder", result.stdout)
            env.pop("GITHUB_TOKEN")
            result = fill(url, env)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("password=", result.stdout)

    def test_sandbox_name_length_boundary(self):
        for path in sorted((sandbox.ROOT / "profiles").glob("*.yaml")):
            profile = sandbox.load_profile(path.stem)
            argument = profile["naming"]
            char = "1" if argument == "number" else "a"
            max_suffix = 19 - len(profile["name_prefix"]) - 1
            with self.subTest(profile=path.stem, length=19):
                plan = sandbox.resolve(profile, **{argument: char * max_suffix})
                self.assertEqual(len(plan["sandbox"]), 19)
                self.assertEqual(plan["create"][plan["create"].index("--name") + 1],
                                 plan["sandbox"])
            with self.subTest(profile=path.stem, length=20):
                with self.assertRaisesRegex(sandbox.ConfigError, "at most 19 characters"):
                    sandbox.resolve(profile, **{argument: char * (max_suffix + 1)})

    def test_documented_profiles_dry_run(self):
        for profile, argument, expected in (
            ("networkwatch", ["--number", "12"], "networkwatch-12"),
            ("exploratory", ["--name", "first"], "explore-first"),
            ("homelab-website", ["--name", "dev"], "homelab-web-dev"),
            ("security-testing", ["--name", "lab"], "security-test-lab"),
        ):
            with self.subTest(profile=profile), \
                 patch.object(sys, "argv", ["sandbox.py", "--profile", profile, *argument, "--dry-run"]), \
                 patch.object(sandbox, "execute") as execute, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(sandbox.main(), 0)
                execute.assert_not_called()
                plan = json.loads(out.getvalue())
                self.assertEqual(plan["sandbox"], expected)
                self.assertEqual(plan["create"][plan["create"].index("--name") + 1], expected)

    def test_exploratory_isolation(self):
        plan = sandbox.resolve(sandbox.load_profile("exploratory"), name="python-lab", cpu=4, memory="8Gi")
        self.assertEqual(plan["sandbox"], "explore-python-lab")
        self.assertIsNone(plan["provider"])
        self.assertFalse(plan["mounts"])
        self.assertNotIn("--driver-config-json", plan["create"])
        self.assertNotIn("postgres", plan["check"][-1])
        self.assertNotIn("NetworkWatch", str(plan))
        self.assertEqual(plan["create"][plan["create"].index("--cpu") + 1], "4")
        self.assertEqual(plan["create"][plan["create"].index("--memory") + 1], "8Gi")
        policy = sandbox.read_yaml(sandbox.ROOT / "policies/exploratory.yaml")
        self.assertEqual(policy["landlock"]["compatibility"], "hard_requirement")
        endpoints = [e["host"] for rule in policy["network_policies"].values() for e in rule["endpoints"]]
        self.assertFalse(any("github" in host for host in endpoints))

    def test_homelab_website_plan_is_project_specific(self):
        profile = sandbox.load_profile("homelab-website")
        plan = sandbox.resolve(profile, name="dev")
        self.assertEqual(plan["sandbox"], "homelab-web-dev")
        self.assertEqual(plan["workspace"], "/sandbox/Homelab-Website")
        self.assertEqual(plan["provider"], "homelab-website-github-rw")
        self.assertFalse(plan["offline"])
        self.assertEqual(plan["build"], [
            "docker", "build", "--pull", "--target", "homelab-website",
            "-t", "openshell-homelab-website:dev", "--build-arg",
            "SANDBOX_WORKSPACE=/sandbox/Homelab-Website", str(sandbox.ROOT),
        ])
        self.assertEqual(plan["mounts"], [{
            "type": "volume", "source": "homelab-website-omp-data",
            "target": "/sandbox/Homelab-Website/.omp", "read_only": False,
        }])
        self.assertEqual(plan["create"][plan["create"].index("--cpu") + 1], "2")
        self.assertEqual(plan["create"][plan["create"].index("--memory") + 1], "4Gi")
        self.assertEqual(plan["create"][plan["create"].index("--policy") + 1],
                         str(sandbox.ROOT / "policies/homelab-website.yaml"))
        checks = plan["check"][-1]
        for check in ("v24.24.0", "11.21.3", "/usr/local/bin/node",
                      "chromium_headless_shell-1255", "gitleaks --help", "omp --version"):
            self.assertIn(check, checks)
        self.assertNotIn("postgres --version", checks)
        self.assertNotIn("NetworkWatch", str(plan))
        self.assertNotIn("networkwatch", str(plan))

    def test_website_policy_is_scoped(self):
        policy = sandbox.read_yaml(sandbox.ROOT / "policies/homelab-website.yaml")
        self.assertEqual(policy["landlock"]["compatibility"], "hard_requirement")
        filesystem = policy["filesystem_policy"]
        self.assertFalse(filesystem["include_workdir"])
        self.assertEqual(set(filesystem["read_write"]),
                         {"/tmp", "/dev/null", "/sandbox/Homelab-Website"})
        self.assertIn("/usr", filesystem["read_only"])
        network = policy["network_policies"]
        self.assertEqual(set(network), {
            "allow_api_anthropic_com_443", "codex_auth", "codex_version_discovery",
            "codex_models", "github_repository_api", "github_repository_push",
            "npm_registry", "npm_signature_trust",
        })
        endpoints = {e["host"] for rule in network.values() for e in rule["endpoints"]}
        self.assertEqual(endpoints, {
            "api.anthropic.com", "auth.openai.com", "registry.npmjs.org",
            "chatgpt.com", "api.github.com", "github.com", "tuf-repo-cdn.sigstore.dev",
        })
        def allowed(rule):
            return {(r["allow"]["method"], r["allow"]["path"])
                    for r in network[rule]["endpoints"][0]["rules"]}
        self.assertEqual(allowed("github_repository_api"), {
            ("GET", "/repos/Nick-NetwrkDef/Homelab-Website"),
            ("*", "/repos/Nick-NetwrkDef/Homelab-Website/**"),
        })
        self.assertEqual(allowed("github_repository_push"), {
            ("GET", "/Nick-NetwrkDef/Homelab-Website.git/info/refs*"),
            ("POST", "/Nick-NetwrkDef/Homelab-Website.git/git-upload-pack"),
            ("POST", "/Nick-NetwrkDef/Homelab-Website.git/git-receive-pack"),
        })
        self.assertEqual(allowed("npm_registry"), {
            ("GET", "/**"), ("HEAD", "/**"),
            ("POST", "/-/npm/v1/security/advisories/bulk"),
            ("POST", "/-/npm/v1/security/audits/quick"),
        })
        self.assertEqual(allowed("codex_version_discovery"),
                         {("GET", "/@openai/codex/latest")})
        for rule in ("npm_registry", "npm_signature_trust"):
            self.assertEqual(network[rule]["binaries"], [{"path": "/usr/local/bin/node"}])
        self.assertEqual(network["npm_signature_trust"]["endpoints"][0]["access"], "read-only")
        for rule in ("github_repository_api", "github_repository_push", "npm_registry"):
            endpoint = network[rule]["endpoints"][0]
            self.assertNotIn("access", endpoint)
            self.assertEqual(endpoint["enforcement"], "enforce")

    def test_website_stages_do_not_change_existing_target_dependencies(self):
        dockerfile = (sandbox.ROOT / "Dockerfile").read_text()
        stages = {}
        current = None
        for line in dockerfile.splitlines():
            if line.startswith("FROM "):
                _, base, _, current = line.split()
                stages[current] = {"base": base, "body": []}
            elif current:
                stages[current]["body"].append(line)
        self.assertEqual(list(stages)[-1], "networkwatch")
        for name, base in {
            "base-tooling": "ubuntu:24.04", "tooling": "base-tooling",
            "agent-tooling": "tooling", "exploratory": "agent-tooling",
            "development": "exploratory", "security-testing": "tooling",
            "networkwatch": "agent-tooling", "homelab-website": "base-tooling",
        }.items():
            self.assertEqual(stages[name]["base"], base)
        self.assertIn("node_22.x", "\n".join(stages["tooling"]["body"]))
        for name in ("base-tooling", "tooling", "agent-tooling", "exploratory",
                     "development", "security-testing", "networkwatch"):
            # Build instructions (not comments) never reference website-only tools.
            body = "\n".join(line for line in stages[name]["body"] if not line.startswith("#"))
            for website_tool in ("website-node", "website-gitleaks", "PLAYWRIGHT_BROWSERS_PATH",
                                 "playwright install", "/usr/local/bin/gitleaks"):
                self.assertNotIn(website_tool, body)
        body = "\n".join(stages["homelab-website"]["body"])
        self.assertIn("USER agent", body)
        self.assertIn("playwright@1.65.2", body)
        self.assertIn("--with-deps --only-shell chromium", body)
        self.assertNotIn("postgres", body)
        self.assertNotIn("awscli", body)

    def test_website_execute_attaches_only_its_provider_and_volume(self):
        plan = sandbox.resolve(sandbox.load_profile("homelab-website"), name="dev")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sandbox.os.environ, {"XDG_RUNTIME_DIR": tmp}), \
             patch.object(sandbox, "run", return_value=subprocess.CompletedProcess([], 0, stdout="")) as run, \
             patch.object(sandbox, "exists", return_value=False), contextlib.redirect_stdout(io.StringIO()):
            sandbox.execute(plan)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual([c for c in commands if c[:4] == ["openshell", "sandbox", "provider", "attach"]], [
            ["openshell", "sandbox", "provider", "attach", plan["sandbox"], plan["provider"], "--wait"],
        ])
        self.assertEqual([c[-1] for c in commands if c[:3] == ["docker", "volume", "create"]],
                         ["homelab-website-omp-data"])
        self.assertIn(plan["build"], commands)
        self.assertIn(plan["check"], commands)
        self.assertIn(plan["create"], commands)

    def test_anthropic_exact_rule_in_both_policies(self):
        expected = {"name": "allow_api_anthropic_com_443",
                    "endpoints": [{"host": "api.anthropic.com", "port": 443}],
                    "binaries": [{"path": "/usr/local/bin/omp"}]}
        for path in ("policies/networkwatch.yaml", "policies/exploratory.yaml"):
            policy = sandbox.read_yaml(sandbox.ROOT / path)
            self.assertEqual(policy["network_policies"][expected["name"]], expected)

    def test_connected_auth_rules_and_no_kilo_executables(self):
        for path in ("policies/networkwatch.yaml", "policies/exploratory.yaml"):
            policy = sandbox.read_yaml(sandbox.ROOT / path)["network_policies"]
            self.assertEqual(policy["codex_auth"]["endpoints"][0]["host"], "auth.openai.com")
            self.assertEqual(policy["codex_models"]["endpoints"][0]["host"], "chatgpt.com")
            self.assertNotIn("anthropic_oauth_refresh", policy)
            self.assertFalse(any(
                endpoint.get("host") == "platform.claude.com"
                for rule in policy.values() for endpoint in rule["endpoints"]
            ))
            self.assertNotIn("kilo", str(policy).lower())
        self.assertNotIn("@kilocode", (sandbox.ROOT / "Dockerfile").read_text())

    def test_security_testing_profile_is_offline(self):
        profile = sandbox.load_profile("security-testing")
        plan = sandbox.resolve(profile, name="lab")
        self.assertTrue(plan["offline"])
        self.assertIsNone(plan["provider"])
        self.assertEqual(plan["mounts"], [])
        self.assertNotIn("--driver-config-json", plan["create"])
        self.assertNotIn("omp", plan["check"][-1])
        policy = sandbox.read_yaml(sandbox.ROOT / profile["policy"])
        self.assertEqual(policy["network_policies"], {})
        self.assertEqual(policy["landlock"]["compatibility"], "hard_requirement")
        self.assertFalse(policy["filesystem_policy"]["include_workdir"])

    def test_offline_policy_fails_closed(self):
        profile = sandbox.load_profile("security-testing")
        plan = sandbox.resolve(profile, name="lab")
        policy = sandbox.read_yaml(sandbox.ROOT / profile["policy"])
        def verify(candidate):
            response = subprocess.CompletedProcess([], 0, stdout=json.dumps({"policy": candidate}))
            with patch.object(sandbox, "run", return_value=response):
                sandbox.verify_offline_effective_policy(plan)
        verify(policy)
        for candidate in (
            {**policy, "network_policies": {"unexpected": {"endpoints": [{"host": "example.com"}]}}},
            {**policy, "landlock": {"compatibility": "best_effort"}},
            {**policy, "filesystem_policy": {**policy["filesystem_policy"], "read_write": ["/tmp", "/"]}},
        ):
            with self.assertRaises(sandbox.ConfigError):
                verify(candidate)
        with patch.object(sandbox, "run", return_value=subprocess.CompletedProcess([], 0, stdout="not JSON")):
            with self.assertRaises(sandbox.ConfigError):
                sandbox.verify_offline_effective_policy(plan)

    def test_offline_rejects_provider_volumes_and_network_policy(self):
        original = sandbox.load_profile("security-testing")
        for field, value in (
            ("provider", "unexpected-provider"),
            ("volumes", [{"source": "unexpected", "target": ".local"}]),
            ("policy", "policies/exploratory.yaml"),
            ("offline", False),
        ):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "profiles").mkdir()
                (root / "policies").mkdir()
                for path in ("security-testing.yaml", "exploratory.yaml"):
                    (root / "policies" / path).write_text((sandbox.ROOT / "policies" / path).read_text())
                profile = copy.deepcopy(original)
                profile[field] = value
                (root / "profiles/security-testing.yaml").write_text(sandbox.yaml.safe_dump(profile))
                with self.assertRaises(sandbox.ConfigError):
                    sandbox.load_profile("security-testing", root)

    def test_invalid_arguments(self):
        profile = sandbox.load_profile("networkwatch")
        for value in ("0", "01", "-1", "1; echo unsafe", "a", "9" * 65):
            with self.subTest(value=value), self.assertRaises(sandbox.ConfigError):
                sandbox.resolve(profile, number=value)
        for kwargs in ({"name": "test"}, {"number": "1", "cpu": 0},
                       {"number": "1", "memory": "0Gi"}):
            with self.assertRaises(sandbox.ConfigError):
                sandbox.resolve(profile, **kwargs)
        for name in ("../networkwatch", "missing", "NetworkWatch"):
            with self.assertRaises(sandbox.ConfigError):
                sandbox.load_profile(name)

    def test_duplicate_yaml_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.yaml"
            path.write_text("name: first\nname: second\n")
            with self.assertRaises(sandbox.ConfigError):
                sandbox.read_yaml(path)

    def test_invalid_profile_fields(self):
        original = sandbox.load_profile("networkwatch")
        for field, value in (("policy", "../policies/networkwatch.yaml"), ("workspace", "/"),
                             ("provider", "--bad"), ("volumes", [
                                 {"source": "one", "target": ".config"},
                                 {"source": "two", "target": ".config/kilo"}])):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "profiles").mkdir()
                (root / "policies").mkdir()
                (root / "policies/networkwatch.yaml").write_text("version: 1\n")
                profile = copy.deepcopy(original)
                profile[field] = value
                (root / "profiles/networkwatch.yaml").write_text(sandbox.yaml.safe_dump(profile))
                with self.assertRaises(sandbox.ConfigError):
                    sandbox.load_profile("networkwatch", root)

    def test_dry_run_no_commands(self):
        with patch.object(sys, "argv", ["sandbox.py", "--number", "9", "--dry-run"]), \
             patch.object(sandbox, "execute") as execute, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(sandbox.main(), 0)
            execute.assert_not_called()
            self.assertEqual(json.loads(out.getvalue())["sandbox"], "networkwatch-9")

    def test_exploratory_execute_skips_provider_and_volumes(self):
        plan = sandbox.resolve(sandbox.load_profile("exploratory"), name="lab")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sandbox.os.environ, {"XDG_RUNTIME_DIR": tmp}), \
             patch.object(sandbox, "run") as run, patch.object(sandbox, "exists", return_value=False), \
             contextlib.redirect_stdout(io.StringIO()):
            sandbox.execute(plan)
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(plan["create"], commands)
        self.assertFalse(any(c[:3] == ["docker", "volume", "create"] for c in commands))
        self.assertFalse(any(c[:4] == ["openshell", "sandbox", "provider", "attach"] for c in commands))

    def test_busy_volume_blocks_build(self):
        plan = sandbox.resolve(sandbox.load_profile("networkwatch"), number="10")
        def fake_run(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, stdout="owner\n")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sandbox.os.environ, {"XDG_RUNTIME_DIR": tmp}), \
             patch.object(sandbox, "run", side_effect=fake_run) as run, patch.object(sandbox, "exists", return_value=False), \
             contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(sandbox.ConfigError, "in use"):
                sandbox.execute(plan)
        self.assertNotIn(plan["build"], [call.args[0] for call in run.call_args_list])


if __name__ == "__main__":
    unittest.main()
